import json
import streamlit as st
import pandas as pd
from fonctions.export import export_workbook
from fonctions.workspace import current_settings, save_current, settings, saved_builds, active_locks
from fonctions.planning import grind_plan, constrained_build, SearchLimit, plan_impacts, simulate_speed
from fonctions.rune_card import rune_card, selectable_runes
from fonctions.rune_visual import rune_label, rune_identity
from fonctions.speed_view import monster_selector, set_selectors, speed_breakdown

english=st.session_state.get('translations_selected')=='English'
def tr(fr,en): return en if english else fr

def craft_labels(kind,code):
    return {
        'Type':{2:tr('Meule','Grind'),4:tr('Meule immémoriale','Immemorial grind'),6:tr('Meule antique','Ancient grind')}[kind],
        tr('Set de la meule','Grind set'):tr('Universelle','Universal') if kind==4 else runes.set.get(code//10000,str(code//10000)),
        'Stat':runes.property.get((code//100)%100,str((code//100)%100)),
        tr('Qualité','Quality'):{4:tr('Héroïque','Hero'),5:tr('Légendaire','Legendary')}.get(code%100,str(code%100)),
    }

st.title(tr('Planification', 'Planning'))
value=current_settings()
runes=st.session_state.data_rune
user_id=st.session_state.get('id_joueur')
builds=saved_builds(user_id) if user_id is not None else []

with st.expander(tr('Protéger mes équipes','Protect my teams'),expanded=False):
    st.caption(tr('Protégez les runes que vous souhaitez garder en place. Elles ne seront pas proposées dans les améliorations ni dans les builds. Protéger un monstre protège aussi les runes qu’il portera lors des prochains imports.', 'Locked runes are excluded from recommendations, grind plans and build searches. Monster locks follow their runes on the next import.'))
    ids=sorted(set(int(v) for v in runes.data.index)|set(value['locked_runes']))
    rune_labels={i:rune_label(runes,i) for i in ids}
    value['locked_runes']=st.multiselect(tr('Runes protégées','Protected runes'),ids,default=value['locked_runes'],format_func=rune_labels.get,key='locks_runes')
    monsters={int(u['unit_id']):st.session_state.identification_monsters.get(u['unit_id'],str(u['unit_id'])) for u in st.session_state.data_json['unit_list']}
    value['locked_monsters']=st.multiselect(tr('Monstres protégés','Protected monsters'),sorted(monsters.keys()|set(value['locked_monsters'])),default=value['locked_monsters'],format_func=lambda i:f'{monsters.get(i,"Absent")} · #{i}',key='locks_monsters')
    labels={int(b['id_build']):f"{b['monstre']} · {b['nom_build']}" for b in builds}
    value['locked_builds']=st.multiselect(tr('Builds enregistrés protégés','Protected saved builds'),sorted(labels.keys()|set(value['locked_builds'])),default=value['locked_builds'],format_func=lambda i:f'{labels.get(i,"Absent")} · #{i}',key='locks_builds')
    if st.button(tr('Enregistrer les verrous','Save locks')):
        save_current()
        st.success(tr('Verrous enregistrés.' if user_id else 'Verrous appliqués à cette session.', 'Locks saved.' if user_id else 'Locks applied to this session.'))
locks=active_locks()
st.caption(tr(f'{len(locks)} runes protégées.', f'{len(locks)} protected runes.'))

tab_names = [tr('Plan de meulage','Grind plan'),tr('Trouver un build','Build criteria'),tr('Préférences','Preferences')]
if st.session_state.pop('_open_build', False):
    st.session_state['ui_planning_tab'] = tab_names[1]
if st.session_state.get('ui_planning_tab') not in tab_names:
    st.session_state.pop('ui_planning_tab', None)
items = st.session_state.data_json['rune_craft_item_list']
priority = st.session_state.get('_priority_id')
overview = st.session_state.get('_overview_plan')
if priority is not None and (not overview or overview[0] != (st.session_state.import_hash, tuple(sorted(locks)))
                             or str(priority) not in overview[1]):
    st.session_state.pop('_priority_id')
    priority = None
if priority is not None:
    # Drill down without replacing saved plan filters or changing its allocation.
    with st.container(border=True):
        title, close = st.columns([3,1])
        title.subheader(tr('Priorité de la vue générale', 'Overview priority'))
        if close.button(tr('Fermer la fiche', 'Close details')):
            st.session_state.pop('_priority_id')
            st.rerun()
        _, _, source = overview
        rune_card(runes, [priority], 'ui_priority_rune', source.groupby('id_rune').max_gain.sum().to_dict(),
                  gain_label=tr('Gain du plan (points)','Plan gain (points)'), plan=source)
stock_tab,build_tab,prefs_tab = st.tabs(tab_names, key='ui_planning_tab', on_change='rerun')
with stock_tab:
    objectives = {'efficiency': tr('Efficience', 'Efficiency'), 'speed': tr('Vitesse', 'Speed'),
                  'score': tr('Score runes', 'Rune score')}
    objective = st.radio(tr('Priorité du plan', 'Plan priority'), list(objectives),
                         format_func=objectives.get, horizontal=True, key='plan_objective')
    if objective == 'score':
        st.caption(tr('Priorité aux points de score par meule. Seules les combinaisons pouvant franchir un palier sont retenues.',
                      'Prioritise score per grind. Only combinations that can cross a tier are included.'))
    elif objective == 'speed':
        st.caption(tr('Seules les meules de vitesse sont réservées.', 'Only speed grinds are reserved.'))
    with st.container(border=True):
        if 'plan_sets' in st.session_state:
            st.session_state.plan_sets=[s for s in st.session_state.plan_sets if s in set(runes.data.rune_set)]
        set_filter,slot_filter=st.columns(2)
        with set_filter:
            sets=st.multiselect(tr('Sets à améliorer','Sets to improve'),sorted(runes.data.rune_set.unique()),key='plan_sets',placeholder=tr('Tous les sets','All sets'))
        with slot_filter:
            slots=st.multiselect(tr('Emplacements (slots)','Rune slots'),list(range(1,7)),key='plan_slots',format_func=lambda n:f'Slot {n}',placeholder=tr('Tous les slots','All slots'))
        st.caption(tr('Sans sélection, tous les sets et slots sont inclus. Les runes protégées sont exclues.', 'Leave filters empty to include all sets and slots. Protected runes are excluded.'))
    plan,remaining=grind_plan(runes,items,locks,sets,slots,objective=objective)
    stock=pd.DataFrame([{**craft_labels(kind,code),tr('Restant','Remaining'):amount} for (kind,code),amount in sorted(remaining.items())])
    a,b,c=st.columns(3)
    a.metric(tr('Runes à améliorer','Runes to improve'),plan.id_rune.nunique())
    b.metric(tr('Meules réservées','Reserved grinds'),len(plan))
    if objective == 'score':
        impacts = plan_impacts(runes, plan)
        c.metric(tr('Gain de score max.','Max score gain'), f'+{impacts.score_delta.sum():g} pts')
    elif objective == 'speed':
        c.metric(tr('Gain SPD cumulé','Total SPD gain'), f'+{(plan.max_grind-plan.current_grind).sum():g}')
    else:
        c.metric(tr('Efficience cumulée','Total efficiency gain'), f'+{plan.max_gain.sum():.2f} pts')
    st.caption(tr('Chaque meule du stock est réservée une seule fois. Les gains indiquent les meilleurs jets possibles.', 'Each grind in your stock is reserved only once. Gains assume the best possible rolls.'))
    if plan.empty:
        if not any(n > 0 and code % 100 in (4,5) for (_,code),n in remaining.items()):
            st.info(tr('Aucune meule héroïque ou légendaire en stock.', 'No hero or legendary grinds in stock.'))
        elif objective == 'score':
            st.info(tr('Aucun palier atteignable avec cette sélection et ce stock.', 'No reachable tier with these filters and stock.'))
        else:
            st.info(tr('Aucune meule compatible. Vérifiez la priorité, les filtres et les protections.',
                       'No matching grind. Check the priority, filters and locks.'))
    else:
        st.subheader(tr('Votre plan de meulage','Your grind plan'))
        order_column,detail_column=st.columns(2)
        with order_column:
            order=st.selectbox(tr('Trier le plan par','Sort plan by'),['gain','slot','set'],format_func=lambda key:{'gain':tr('Gain le plus élevé','Highest gain'),'slot':tr('Slot','Slot'),'set':tr('Set','Set')}[key],key='plan_sort')
        with detail_column:
            detailed=st.toggle(tr('Afficher toutes les statistiques','Show all stats'),key='ui_plan_details')
        shown=pd.DataFrame([{**rune_identity(runes,int(row.id_rune)),**craft_labels(row.craft_type,row.craft_type_id),
              tr('Meule actuelle','Current grind'):row.current_grind,
              tr('Meule maximale','Maximum grind'):row.max_grind,
              tr('Cible totale', 'Target total'): row.target_total,
              tr('Gain max.','Max gain'):round(row.max_gain,2)} for row in plan.itertuples()])
        if shown['Slot'].isna().any():
            st.warning(tr('Certaines runes du plan ne peuvent pas être identifiées. Réimportez votre fichier pour actualiser leurs informations.', 'Some runes in this plan could not be identified. Import your file again to refresh their details.'))
        gain_column=tr('Gain max.','Max gain')
        keys=[gain_column,'Slot'] if order=='gain' else ['Slot',gain_column] if order=='slot' else ['Set','Slot',gain_column]
        directions=[False,True] if order=='gain' else [True,False] if order=='slot' else [True,True,False]
        shown=shown.sort_values(keys,ascending=directions,kind='stable')
        compact=['Set','Slot',tr('Équipée sur','Equipped on'),'Stat',tr('Qualité','Quality'),tr('Meule actuelle','Current grind'),tr('Meule maximale','Maximum grind'),gain_column]
        ordered_ids = plan.loc[shown.index,'id_rune']
        selectable_runes(shown if detailed else shown[compact], ordered_ids, 'ui_plan_rune',
                         height=min(440, 38 + 35 * len(shown)),
                         column_config={gain_column:st.column_config.NumberColumn(format='%.2f')})
        notes = {
            'efficiency': tr('Le plan commence par les meules qui peuvent apporter le plus d’efficience.',
                             'The plan starts with the grinds that can add the most efficiency.'),
            'speed': tr('Le plan commence par les meules qui peuvent apporter le plus de vitesse.',
                        'The plan starts with the grinds that can add the most speed.'),
            'score': tr('Le plan privilégie les combinaisons qui rapportent le plus de points de score par meule.',
                        'The plan prioritises combinations that can earn the most score points per grind.')
        }[objective] + tr(
            ' Chaque meule est réservée une seule fois. Changer le tri ne change pas les réservations. '
            'Les gains supposent les meilleurs jets. Une autre répartition peut donner un meilleur résultat. '
            'La simulation exclut les gemmes et ne modifie rien dans le jeu.',
            ' Each grind is reserved once. Sorting does not change reservations. Gains assume the best rolls. '
            'A different distribution may give better results. The simulation excludes gems and makes no in-game changes.')
        st.download_button(tr('Télécharger le plan Excel','Download Excel plan'),export_workbook({tr('Plan','Plan'):shown.assign(ID=ordered_ids),tr('Stock restant','Remaining stock'):stock,tr('À lire','Read me'):pd.DataFrame({tr('Informations','Information'):[notes]})}),
                           'plan-meulage.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',on_click='ignore',icon='📥')
        with st.expander(tr('Fiche d’une rune','Rune details'),expanded=True):
            rune_card(runes, ordered_ids, 'ui_plan_rune', plan.groupby('id_rune').max_gain.sum().to_dict(),
                      gain_label=tr('Gain du plan (points)','Plan gain (points)'), plan=plan)
            selected = st.session_state.get('ui_plan_rune')
            if objective == 'score' and selected in impacts.index:
                impact = impacts.loc[selected]
                st.info(tr('Toutes les meules de cette rune réunies', 'All grinds for this rune combined') +
                        f' · {impact.current:.2f} → {impact.projected:.2f} % · +{impact.score_delta:g} pts')
        with st.expander(tr('Comment lire ce plan ?','How to read this plan')):
            st.write(notes)
    if remaining:
        with st.expander(tr('Stock restant après réservation','Stock after reservation')):
            st.dataframe(stock,hide_index=True,width='stretch',height='content')

with build_tab:
    st.subheader(tr('Les critères de votre build','Your build criteria'))
    primary, secondary = set_selectors('plan')
    base = monster_selector('ui_plan_monster')
    st.caption(tr('Choisissez un monstre pour inclure sa vitesse de base et le bonus Swift de 25 %. Runes +12 et plus, hors bâtiments et leader.',
                  'Choose a monster to include its base speed and the 25% Swift bonus. Uses +12 or higher runes, excluding buildings and leader skills.'))
    speed_column,slot_column=st.columns(2)
    if base:
        speed = speed_column.number_input(tr('Vitesse totale minimale du monstre', 'Minimum total monster speed'),
                                          0, 1000, step=1, key='plan_total_speed')
    else:
        speed = speed_column.number_input(tr('Vitesse minimale apportée par les runes','Minimum speed from runes'),
                                          0, 400, step=1, key='plan_speed')
    slot2=slot_column.checkbox(tr('Principale SPD en slot 2','SPD main in slot 2'),value=True,key='plan_slot2')
    signature=(st.session_state.import_hash,primary,secondary,slot2,tuple(sorted(locks)),speed)
    cached=st.session_state.get('_build_result')
    # Changing monster can change both the target type and the fastest build.
    refresh = cached and cached[0][:-1] == signature[:-1] and cached[2] != base
    if st.button(tr('Rechercher le build','Search build'),type='primary') or refresh:
        st.session_state.pop('_build_result',None)
        with st.spinner(tr('Recherche…','Searching…')):
            try:
                # Retain the fastest feasible set even when it misses the requested minimum.
                build=constrained_build(runes.data_set,primary,secondary,locked=locks,slot2_speed=slot2,base_speed=base)
            except SearchLimit as error:
                st.warning(str(error))
            else:
                st.session_state['_build_result']=(signature,build,base)
    cached=st.session_state.get('_build_result')
    if cached and cached[0] != signature:
        st.info(tr('Les critères ou les verrous ont changé. Relancez la recherche pour actualiser le build.', 'Criteria or locks changed. Run the search again to update the build.'))
    elif cached:
        build=cached[1]
        if build.empty:
            st.info(tr('Aucun build ne correspond à vos critères parmi les runes non protégées.', 'No build satisfies these criteria and locks.'))
        else:
            offset = speed_breakdown(base, build)
            current = offset + int(build.spd.sum())
            prefix = '' if base else '+'
            if current < speed:
                missing = speed - current
                st.warning(tr(f'Maximum actuel {prefix}{current} SPD · il manque {missing} SPD pour atteindre {prefix}{speed}.',
                              f'Current maximum {prefix}{current} SPD · {missing} SPD short of {prefix}{speed}.'))
            elif base and speed:
                st.success(tr(f'Objectif de {speed} SPD atteint.', f'Target of {speed} SPD reached.'))
            elif not base:
                st.success(f"SPD +{current} · ACC +{build.acc.sum():g}%")
            st.subheader(tr('Simuler le meulage de ce build', 'Simulate grinds for this build'))
            st.caption(tr('Scénario indépendant du plan général, limité aux six runes choisies. Les jets sont aléatoires.',
                          'Separate from the general plan. Only these six runes are considered. Rolls are random.'))
            _, full_plan = simulate_speed(runes, items, build)
            excluded, budget = [], None
            if len(full_plan):
                left, right = st.columns([1, 2])
                # All possible reservations are selected for each new build.
                suffix = '_'.join(map(str, build.id_rune))
                budget = left.number_input(tr('Meules SPD à utiliser', 'Speed grinds to use'), 0, len(full_plan),
                                           value=len(full_plan), key='sim_budget_' + suffix)
                excluded = right.multiselect(tr('Écarter du meulage', 'Skip grinding'), list(map(int, build.id_rune)),
                                             placeholder=tr('Aucune rune écartée', 'No runes excluded'),
                                             format_func=lambda i: rune_label(runes, i), key='sim_skip_' + suffix)
            else:
                st.info(tr('Aucune meule SPD du stock ne peut améliorer ce build.',
                           'No speed grinds in stock can improve this build.'))
            simulation, reserved = simulate_speed(runes, items, build, excluded, budget)
            ceiling = offset + int(simulation.projected_spd.sum())
            score_delta = plan_impacts(runes, reserved).score_delta.sum()
            a,b,c = st.columns(3)
            a.metric(tr('Gain maximal', 'Maximum gain') if base else tr('Vitesse actuelle', 'Current speed'),
                     f'+{ceiling-current if base else current} SPD',
                     delta=tr(f'Cible {prefix}{speed}', f'Target {prefix}{speed}') if speed else tr('Sans minimum', 'No minimum'),
                     delta_color='off', delta_arrow='off')
            b.metric(tr('Meilleurs jets', 'Best rolls'), f'{prefix}{ceiling} SPD', None if base else f'+{ceiling-current} SPD')
            c.metric(tr('Score runes projeté', 'Projected rune score'), f'{int(st.session_state.score + score_delta)} pts',
                     f'{score_delta:+g} pts' if score_delta else tr('Inchangé', 'Unchanged'),
                     delta_color='off' if not score_delta else 'normal', delta_arrow='up' if score_delta else 'off')
            if current < speed:
                if ceiling >= speed:
                    st.info(tr('Objectif atteignable avec les meilleurs jets.', 'Best rolls can reach this target.'))
                else:
                    st.info(tr(f'Il manquerait encore {speed-ceiling} SPD sur ce build.',
                               f'This build would still be {speed-ceiling} SPD short.'))
            grind_label = tr('Meule réservée', 'Reserved grind')
            projection = tr('SPD max.', 'Max SPD')
            allocations = {}
            for row in reserved.itertuples():
                labels = craft_labels(row.craft_type, row.craft_type_id)
                allocations[int(row.id_rune)] = f"{labels[tr('Qualité','Quality')]} · {labels[tr('Set de la meule','Grind set')]} · +{row.current_grind:g} → +{row.max_grind:g}"
            build_table = pd.DataFrame([
                {**rune_identity(runes,row.id_rune), 'SPD':row.spd, projection:row.projected_spd,
                 grind_label:allocations.get(row.id_rune, '—'), 'ACC (%)':row.acc, 'ID':str(row.id_rune)}
                for row in simulation.itertuples()])
            columns = ['Set','Slot',tr('Équipée sur','Equipped on'),'SPD',projection,grind_label,'ACC (%)']
            selectable_runes(build_table[columns], build.id_rune, 'ui_build_rune', height='content')
            sheets = {'Build': build_table}
            if base:
                sheets[tr('Vitesse','Speed')] = pd.DataFrame([{
                    'Base': base, 'Runes': current-offset, 'Swift': offset-base, 'Total': current,
                    tr('Meilleurs jets','Best rolls'): ceiling, tr('Cible','Target'): speed
                }])
            st.download_button(tr('Télécharger le build Excel','Download Excel build'),export_workbook(sheets),'build.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',on_click='ignore',icon='📥')
            with st.expander(tr('Examiner les runes du build','Inspect build runes'), expanded=True):
                rune_card(runes, build.id_rune, 'ui_build_rune', reserved.groupby('id_rune').max_gain.sum().to_dict(),
                          gain_label=tr('Gain du plan (points)','Plan gain (points)'), plan=reserved)

with prefs_tab:
    st.caption(tr('Retrouvez vos filtres et vos runes protégées lors de votre prochaine visite. En mode local, exportez vos préférences pour les réutiliser plus tard. Les objectifs se sauvegardent sur leurs pages respectives.', 'Save filters, columns, criteria and locks. Goals remain saved from their own pages. Without saved history, export preferences to restore them later.'))
    if st.button(tr('Enregistrer mes préférences','Save my preferences')):
        save_current()
        st.success(tr('Préférences enregistrées.' if user_id else 'Préférences prêtes à exporter.', 'Preferences saved.' if user_id else 'Preferences ready to export.'))
    st.download_button(tr('Exporter les préférences','Export preferences'),json.dumps(value,ensure_ascii=False,indent=2),'sw-preferences.json','application/json',on_click='ignore')
    portable=st.file_uploader(tr('Restaurer des préférences','Restore preferences'),type=['json'],key='preferences_upload')
    if portable is not None and st.button(tr('Restaurer','Restore')):
        try:
            restored=settings(json.loads(portable.getvalue()))
        except (ValueError,TypeError,UnicodeError):
            st.error(tr('Fichier de préférences incompatible.', 'Incompatible preferences file.'))
        else:
            st.session_state['_workspace']=restored
            st.session_state['_restore_preferences']=True
            st.rerun()
