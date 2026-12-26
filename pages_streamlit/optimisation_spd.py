from fonctions.access import require_saved_page
require_saved_page()

import streamlit as st
from fonctions.analysis import fastest_build
from fonctions.journey import tr
from fonctions.rune_card import rune_card
from fonctions.speed_view import monster_selector, set_selectors, speed_breakdown
from fonctions.visuel import css
from fonctions.workspace import active_locks

css()
if not st.session_state.get('submitted'):
    st.switch_page('pages_streamlit/upload.py')

st.title(tr('Meilleure vitesse', 'Best speed'))
primary, secondary = set_selectors('ui_speed')
base = monster_selector('ui_speed_monster', prefer_monster=True)
st.session_state.setdefault('ui_speed_slot2', True)
slot2 = st.checkbox(tr('Principale SPD en slot 2', 'SPD main in slot 2'), key='ui_speed_slot2')
st.caption(tr('« Libre » autorise tous les sets. Les runes protégées, les bâtiments et le leader sont exclus.',
              '“Any” allows all sets. Locked runes, buildings and leader skills are excluded.'))

runes = st.session_state.data_rune
candidates = runes.data_set.loc[~runes.data_set.index.isin(active_locks())]
build, raw = fastest_build(candidates, primary, secondary, slot2, base_speed=base)
st.session_state.optimisation = build, raw
if build.empty:
    st.info(tr('Aucune combinaison compatible.', 'No compatible build.'))
else:
    if not base:
        st.metric(tr('Vitesse des runes', 'Rune speed'), f'+{raw} SPD')
    speed_breakdown(base, build)
    st.dataframe(build.reset_index().rename(columns={
        'rune_slot': 'Slot', 'id_rune': 'ID', 'rune_set': 'Set', 'spd': 'SPD',
        'main_type': tr('Principale', 'Main stat'), 'main_value': tr('Valeur', 'Value')
    }), hide_index=True, width='stretch')
    with st.expander(tr('Retrouver les runes de ce build', 'Find the runes in this build')):
        rune_card(runes, build.id_rune, 'ui_speed_rune')
