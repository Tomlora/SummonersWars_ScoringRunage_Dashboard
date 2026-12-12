"""Comparison on selected stats, including equality and an optional innate."""
import pandas as pd
from fonctions.analysis import SUBS


def compare_equipment(data, criteria, *, innate=None, artifact=False):
    """Return strictly better and tied items. Missing stats never satisfy zero."""
    matches = pd.Series(True, index=data.index)
    better = pd.Series(False, index=data.index)
    if innate is not None:
        stat, threshold = innate
        matches &= data.innate_type.eq(stat) & data.innate_value.ge(threshold)
        better |= data.innate_value.gt(threshold)
    suffix = '_value' if artifact else '_value_total'
    for stat, threshold in criteria:
        values = pd.concat([data[sub + suffix].where(data[sub].eq(stat)) for sub in SUBS], axis=1)
        # Multiple legacy artifact stats may share one merged name.
        maximum = values.max(axis=1)
        matches &= maximum.ge(threshold)
        better |= maximum.gt(threshold)
    return data[matches & better], data[matches & ~better]


def comparison_results(data, criteria, *, innate=None, artifact=False):
    import streamlit as st
    from fonctions.journey import tr
    if not criteria and not innate:
        st.info(tr('Choisissez au moins une statistique à comparer.', 'Select at least one stat to compare.'))
        return
    if len(set(s for s, _ in criteria)) != len(criteria):
        st.warning(tr('Choisissez des sous-statistiques distinctes.', 'Choose distinct substats.'))
        return
    better, tied = compare_equipment(data, criteria, innate=innate, artifact=artifact)
    labels = [tr('Supérieur sur au moins un critère', 'Better on at least one criterion'),
              tr('À égalité sur tous les critères', 'Equal on every criterion')]
    for col, label, match in zip(st.columns(2), labels, (better, tied)):
        col.metric(label, len(match))
    if better.empty:
        st.info(tr('Aucun équipement ne dépasse un seuil en respectant tous les autres.',
                   'No item beats a threshold while meeting all the others.'))
    if better.empty and tied.empty:
        return
    owner = 'arte_equiped' if artifact else 'rune_equiped'
    columns = {owner: tr('Équipement', 'Equipped on'), 'level': tr('Niveau','Level'),
               'efficiency': tr('Efficience (%)','Efficiency (%)'), 'main_type': tr('Principale','Main stat')}
    if not artifact:
        columns.update(rune_set='Set', innate_type=tr('Innée','Innate'), innate_value=tr('Valeur innée','Innate value'))
    elif 'index' in data:
        columns = {'index': 'ID', **columns}
    for i, sub in enumerate(SUBS, 1):
        columns[sub] = tr(f'Sous-stat. {i}', f'Substat {i}')
        columns[sub + ('_value' if artifact else '_value_total')] = tr(f'Valeur {i}', f'Value {i}')
    for i, (label, match) in enumerate(zip(labels, (better, tied))):
        if match.empty:
            continue
        ordered = match.sort_values('efficiency', ascending=False)
        with st.expander(label, expanded=not i or better.empty):
            st.dataframe(ordered[list(columns)].rename(columns=columns), width='stretch')
            if not artifact:
                from fonctions.rune_card import rune_card
                rune_card(st.session_state.data_rune, ordered.index, 'ui_upgrade_rune' + ('_ties' if i else ''))
