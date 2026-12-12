"""Save only edited rune tasks, atomically, without erasing hidden tasks."""
import re
import pandas as pd
from sqlalchemy import inspect, text
from fonctions.access import require_user
from fonctions.gestion_bdd import connection, transaction

FIELDS={'notes':"TEXT DEFAULT ''",'stat_to_replace':"TEXT DEFAULT ''",'stat_objectif':"TEXT DEFAULT ''",'fait':'BOOLEAN DEFAULT FALSE'}


def load_tasks(user_id):
    require_user(user_id)
    with connection() as conn:
        if not inspect(conn).has_table('sw_todolist'):
            return pd.DataFrame(columns=list(FIELDS),index=pd.Index([],name='id_rune'))
        data=pd.read_sql(text('SELECT * FROM sw_todolist WHERE id_joueur=:id'),conn,params={'id':int(user_id)})
    if 'notes' not in data and 'note' in data:
        data=data.rename(columns={'note':'notes'})
    return data.drop_duplicates('id_rune',keep='last').set_index('id_rune').reindex(columns=list(FIELDS)).fillna({'notes':'','stat_to_replace':'','stat_objectif':'','fait':False})


def save_tasks(user_id, edited):
    require_user(user_id)
    with transaction() as conn:
        conn.execute(text('CREATE TABLE IF NOT EXISTS sw_todolist (id_joueur BIGINT NOT NULL,id_rune BIGINT NOT NULL,notes TEXT,stat_to_replace TEXT,stat_objectif TEXT,fait BOOLEAN)'))
        columns={c['name'] for c in inspect(conn).get_columns('sw_todolist')}
        for name,definition in FIELDS.items():
            if name not in columns:
                conn.execute(text(f'ALTER TABLE sw_todolist ADD COLUMN {name} {definition}'))
                if name=='notes' and 'note' in columns:
                    conn.execute(text("UPDATE sw_todolist SET notes=COALESCE(note,'')"))
        for rune_id,row in edited.iterrows():
            params={'id':int(user_id),'rune':int(rune_id),**{key:(bool(row[key]) if pd.notna(row[key]) else False) if key=='fait' else (str(row[key]) if pd.notna(row[key]) else '') for key in FIELDS}}
            conn.execute(text('DELETE FROM sw_todolist WHERE id_joueur=:id AND id_rune=:rune'),params)
            if params['fait'] or any(params[key].strip() for key in FIELDS if key!='fait'):
                conn.execute(text('INSERT INTO sw_todolist (id_joueur,id_rune,notes,stat_to_replace,stat_objectif,fait) VALUES (:id,:rune,:notes,:stat_to_replace,:stat_objectif,:fait)'),params)


# Keep manual notes and targets readable on older deployments. Only the exact
# generated syntax is evaluated; all other free text remains manual.
_TARGET = re.compile(r'(HP%?|ATQ%?|DEF%?|SPD) >= ([0-9]+(?:\.[0-9]+)?)')


def plan_target(plan, rune_id):
    rows = plan[plan.id_rune == str(rune_id)]
    return ', '.join(f'{r.stat} >= {r.target_total:g}' for r in rows.itertuples())


def task_statuses(tasks, records, properties):
    """Compare total substats in an import with each open, measurable target."""
    result = {}
    for rid, task in tasks.iterrows():
        terms = [_TARGET.fullmatch(s) for s in str(task.stat_objectif).split(', ')]
        if task.fait or not all(terms):
            continue
        record = records.get(str(rid))
        if record is None:
            result[int(rid)] = 'missing'
            continue
        totals = {properties.get(s[0]): s[1] + s[3] for s in record['sec_eff']}
        reached = all(t[1] in totals and totals[t[1]] >= float(t[2]) for t in terms)
        result[int(rid)] = 'reached' if reached else 'pending'
    return result


def task_label(status):
    from fonctions.journey import tr
    return {'reached': tr('Objectif atteint', 'Target met'),
            'pending': tr('Encore à faire', 'Pending'),
            'missing': tr('Rune absente', 'Rune missing')}.get(status, '—')


def current_statuses(tasks, runes):
    raw = runes.data_json
    records = {str(r['rune_id']): r for group in [raw, *raw['unit_list']] for r in group['runes']}
    return task_statuses(tasks, records, runes.property)
