import streamlit as st
from fonctions.widgets import selectbox
from fonctions.equipment import comparison_results
from fonctions.journey import tr
from fonctions.visuel import page_header

MEULABLES = {'HP','HP%','ATQ','ATQ%','DEF','DEF%','SPD'}

@st.cache_data
def max_sub_by_proc(proc):
    "1 à 4"

    proc += 1  # le proc à +0
    sub_max = {'HP': (375 * proc) * 2,  # PV flat
               'HP%': 8 * proc,  # PV%
               'ATQ': (20 * proc) * 2,  # ATQ FLAT
               'ATQ%': 8 * proc,  # ATQ%
               'DEF': (20 * proc) * 2,  # DEF FLAT
               'DEF%': 8 * proc,  # DEF %
               'SPD': 6 * proc,  # SPD
               'CRIT': 6 * proc,  # CRIT
               'DCC': 7 * proc,  # DCC
               'RES': 8 * proc,  # RES
               'ACC': 8 * proc}  # ACC
    return sub_max


def criterion(n):
    stat, rolls, value, grind, limit = st.columns([1.3,1,1,1,1])
    with stat:
        selected = selectbox(tr(f'Sous-statistique {n}', f'Substat {n}'), max_sub_by_proc(4), key=f'substat{n}')
    if selected is None:
        return None
    proc = rolls.number_input(tr('Procs', 'Rolls'), 0, 4, key=f'proc{n}')
    base = value.number_input(tr('Valeur de base', 'Base value'), min_value=0, key=f'value{n}')
    extra = 0
    if selected in MEULABLES:
        extra = grind.number_input(tr('Meule', 'Grind'), min_value=0, key=f'meule{n}')
    maximum = max_sub_by_proc(proc)[selected]
    limit.metric(tr('Base max.', 'Max base'), maximum, delta=base-maximum)
    return selected, base + extra


def upgrade_r():
    from fonctions.workspace import active_locks
    data = st.session_state.data_rune.data_set
    data = data.loc[~data.index.isin(active_locks())]
    if data.empty:
        st.info(tr('Aucune rune +12 ou plus disponible.', 'No available +12 or higher runes.'))
        return
    first, second, third = st.columns(3)
    with first:
        selected = selectbox('Set', data.rune_set.unique().tolist())
    if selected is not None:
        data = data[data.rune_set == selected]
    slot = second.selectbox('Slot', sorted(data.rune_slot.unique().tolist()))
    data = data[data.rune_slot == slot]
    with third:
        main = selectbox(tr('Principale', 'Main stat'), data.main_type.unique().tolist())
    if main is not None:
        data = data[data.main_type == main]

    first, second = st.columns(2)
    with first:
        innate = selectbox(tr('Innée facultative', 'Optional innate'), max_sub_by_proc(4), key='innate')
    minimum = second.number_input(tr('Valeur innée minimale', 'Minimum innate value'),
                                  min_value=0, key='value0', disabled=innate is None)
    criteria = [term for n in range(1,5) if (term := criterion(n))]
    comparison_results(data, criteria, innate=(innate, minimum) if innate else None)


page_header(tr('Comparer une rune', 'Compare a rune'),
            tr('Comparez les totaux avec meules. Une rune supérieure atteint tous les seuils et en dépasse au moins un.',
               'Compare totals including grinds. A better rune meets every threshold and exceeds at least one.'))
upgrade_r()
