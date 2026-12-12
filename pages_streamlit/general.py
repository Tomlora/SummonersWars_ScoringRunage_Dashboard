import pandas as pd
import plotly.express as px
import streamlit as st
from html import escape
from fonctions.visuel import css,apply_plotly_theme
from fonctions.journey import tr, SCORES, score_labels
from fonctions.workspace import current_settings, save_current, active_locks
from fonctions.planning import grind_plan, plan_impacts
from fonctions.rune_visual import equipped_on, stat_text
from params.coef import coef_set


def shortcuts():
    labels = st.session_state.get('_shortcut_labels', {})
    prefs = current_settings()
    with st.popover(tr('Raccourcis', 'Shortcuts'), icon=':material/star:', width='stretch'):
        chosen = st.multiselect(tr('En tête du menu · 3 pages maximum', 'Top of menu · up to 3 pages'),
                                list(labels), format_func=labels.get, max_selections=3,
                                default=[p for p in prefs['shortcuts'] if p in labels], key='shortcut_picker')
        if st.button(tr('Appliquer les raccourcis', 'Apply shortcuts'), width='stretch'):
            prefs['shortcuts'] = chosen
            save_current()
            st.rerun()


def priorities():
    runes = st.session_state.data_rune
    locks = active_locks()
    signature = (st.session_state.import_hash, tuple(sorted(locks)))
    cached = st.session_state.get('_overview_plan')
    ready = cached and cached[0] == signature
    analyse, build, optimise = st.columns(3)
    if analyse.button(tr('Recalculer mes priorités', 'Refresh priorities') if ready else
                      tr('Calculer mes priorités', 'Find my priorities'),
                      type='primary', icon=':material/auto_awesome:', width='stretch'):
        with st.spinner(tr('Réservation des meules…', 'Allocating grinds…')):
            plan, _ = grind_plan(runes, st.session_state.data_json['rune_craft_item_list'], locks)
            top = plan.groupby('id_rune', sort=False).max_gain.sum().sort_values(ascending=False, kind='stable').head(3)
            cached = (signature, top.index.tolist(), plan[plan.id_rune.isin(top.index)].copy())
            st.session_state['_overview_plan'] = cached
            ready = True
    if build.button(tr('Trouver un build', 'Find a build'), icon=':material/speed:', width='stretch'):
        st.session_state.pop('_priority_id', None)
        st.session_state['_open_build'] = True
        st.switch_page('pages_streamlit/planning.py')
    if optimise.button(tr('Optimiser mes runes', 'Optimise runes'), icon=':material/tune:', width='stretch'):
        st.switch_page('pages_streamlit/optimisation.py')
    if not ready:
        return
    _, ids, plan = cached
    if not ids:
        st.info(tr('Aucune meule compatible avec les runes disponibles. Consultez le potentiel dans Optimisation.',
                   'No matching grind for available runes. Check potential in Optimisation.'))
        return
    impacts = plan_impacts(runes, plan)
    st.caption(tr('Priorités par gain d’efficience · stock partagé · meilleurs jets possibles',
                  'Priorities by efficiency gain · shared stock · best possible rolls'))
    for col, rid in zip(st.columns(len(ids)), ids):
        row = runes.data.loc[int(rid)]
        impact = impacts.loc[int(rid)]
        with col.container(border=True):
            st.markdown(f'**{row.rune_set} · Slot {row.rune_slot}**')
            st.caption(equipped_on(row))
            targets = ' · '.join(stat_text(runes, s.stat, s.target_total)
                                 for s in plan[plan.id_rune == rid].itertuples())
            st.markdown(tr('Meuler', 'Grind') + f' **{targets}**')
            if pd.notna(impact.projected):
                st.write(f'{impact.current:.2f} → {impact.projected:.2f} %')
                st.caption(tr('Score runes', 'Rune score') + f'  +{impact.score_delta:g} pts')
            else:
                st.caption(tr('Efficience indisponible', 'Efficiency unavailable'))
            if st.button(tr('Voir la rune', 'View rune'), key='priority_' + rid, width='stretch'):
                st.session_state['_priority_id'] = int(rid)
                st.switch_page('pages_streamlit/planning.py')

def general_page():
    css()
    if not st.session_state.get('analysis_ready'):
        st.info(tr('Importez un JSON pour commencer.','Import a JSON to get started.'))
        return
    left, right = st.columns([3,1], vertical_alignment='center')
    left.markdown(f'<h3>{escape(st.session_state.pseudo)}</h3>', unsafe_allow_html=True)
    with right:
        shortcuts()
    summary = st.session_state.get('import_summary') or {}
    deltas = summary.get('deltas', {})
    previous = summary.get('previous_date')
    if deltas and previous:
        baseline = tr('Évolution depuis le ', 'Change since ') + previous
    elif previous:
        baseline = tr('Méthode différente ou inconnue · écarts indisponibles',
                      'Different or unknown method · changes unavailable')
    else:
        baseline = tr('Premier relevé', 'First report')
    guild = st.session_state.guilde
    st.caption(' · '.join(x for x in (guild if guild != 'Aucune' else '', st.session_state.report_date, baseline) if x))
    for col, (name, label) in zip(st.columns(4), score_labels().items()):
        delta = deltas.get(name)
        points = int(st.session_state[SCORES[name]])
        col.metric(label, f'{points:,} pts'.replace(',', ' '),
                   delta=None if delta is None else f'{delta:+d} pts',
                   delta_color='normal' if delta else 'off')
    priorities()
    if st.session_state.get('id_joueur') is not None:
        from fonctions.tasks import load_tasks, current_statuses
        tracked = load_tasks(st.session_state.id_joueur)
        if not tracked.empty:
            statuses = current_statuses(tracked, st.session_state.data_rune)
            if statuses:
                count = list(statuses.values()).count('reached')
                st.page_link('pages_streamlit/todolist.py', icon=':material/task_alt:',
                             label=tr(f'{count} sur {len(statuses)} objectifs atteints · Vérifier mes tâches',
                                      f'{count} of {len(statuses)} targets met · Review tasks'))
    with st.expander(tr('Comprendre les scores','Understand the scores')):
        st.caption(f"{st.session_state.scoring_version} · {st.session_state.analysis_seconds:.2f} s")
        st.write(tr('Runes : 1, 2 ou 3 points pour les paliers [100,110[, [110,120[ et ≥120, multipliés par le coefficient du set. Le gain potentiel est une limite théorique, pas une promesse de résultat.', 'Runes: 1, 2 or 3 points for tiers [100,110), [110,120) and ≥120, multiplied by the set coefficient. Potential gain is a theoretical limit, not a guaranteed outcome.'))
        st.dataframe(pd.DataFrame(coef_set.items(),columns=['Set',tr('Coefficient','Weight')]),hide_index=True,width='stretch')
        st.caption(tr('Les historiques existants ne sont pas recalculés. Les corrections de méthode peuvent créer une rupture avec les anciens relevés.', 'Existing history is not recalculated. Method corrections can create a discontinuity with older snapshots.'))
    choice=st.segmented_control(tr('Analyse','Analysis'),['Scores',tr('Statistiques','Statistics'),tr('Monstres','Monsters')],default='Scores',key='overview_view')
    if not choice or choice=='Scores':
        st.dataframe(st.session_state.tcd.drop(columns=['id','date'],errors='ignore'),width='stretch')
        names={'runes':'Runes','speed':tr('Vitesse','Speed'),'artifacts':tr('Artéfacts','Artifacts'),'quality':tr('Qualité','Quality'),'com2us':'Com2us'}
        detail=st.selectbox(tr('Détail','Detail'),list(names),format_func=names.get,key='ui_overview_detail')
        key={'runes':'tcd_detail_score','speed':'tcd_spd','artifacts':'tcd_arte','quality':'df_scoring_quality','com2us':'df_scoring_com2us_summary'}[detail]
        st.dataframe(st.session_state[key].rename(columns=str),width='stretch')
    elif choice==tr('Statistiques','Statistics'):
        avg=st.session_state.data_avg
        st.dataframe(avg,width='stretch')
        if not avg.empty:
            st.plotly_chart(apply_plotly_theme(px.bar(avg,y=['moyenne','max'],barmode='group')),width='stretch')
            st.plotly_chart(apply_plotly_theme(px.pie(avg,names=avg.index,values='Nombre runes')),width='stretch')
    else:
        monsters=st.session_state.df_mobs.copy()
        reference=st.session_state.swarfarm
        if not reference.empty:
            monsters=monsters.merge(reference,left_on='id_monstre',right_on='com2us_id',how='left')
        mode=st.selectbox(tr('Collection','Collection'),['Box','2A','LD',tr('Autel de scellement','Sealed shrine')])
        if mode==tr('Autel de scellement','Sealed shrine'):
            monsters=pd.DataFrame(st.session_state.data_json.get('unit_storage_list',[]))
            if not monsters.empty and not reference.empty:
                monsters=monsters.merge(reference,left_on='unit_master_id',right_on='com2us_id',how='left')
        elif mode=='2A' and 'awaken_level' in monsters:
            monsters=monsters[monsters.awaken_level==2]
        elif mode=='LD' and 'element' in monsters:
            monsters=monsters[monsters.element.isin(['Light','Dark'])]
        query=st.text_input(tr('Rechercher un monstre','Find a monster'))
        name='name' if 'name' in monsters else 'name_monstre'
        if query and name in monsters:
            monsters=monsters[monsters[name].astype(str).str.contains(query,case=False,regex=False)]
        star_column='natural_stars' if mode=='LD' else '*' if '*' in monsters else 'class'
        if star_column in monsters:
            stars=st.multiselect(tr('Étoiles','Stars'),sorted(monsters[star_column].dropna().unique()))
            if stars:monsters=monsters[monsters[star_column].isin(stars)]
        if monsters.empty:
            st.info(tr('Aucun monstre pour cette sélection.','No monsters for this selection.'))
        else:
            number=st.number_input('Page',1,max(1,(len(monsters)+23)//24),1,key='monsters_page')
            shown=monsters.iloc[(number-1)*24:number*24].copy()
            columns=[c for c in [name,star_column,'level','quantity','Date_invocation'] if c in shown]
            if 'image_filename' in shown and shown.image_filename.fillna('').ne('').any():
                shown['Image']='https://swarfarm.com/static/herders/images/monsters/'+shown.image_filename.fillna('')
                columns.insert(0,'Image')
            st.dataframe(shown[columns],hide_index=True,width='stretch',column_config={'Image':st.column_config.ImageColumn()})

if __name__=='__main__':
    general_page()
