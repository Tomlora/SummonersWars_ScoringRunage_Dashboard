"""Shared monster stat rules, free set search, and guided filters."""
from itertools import product
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from fonctions.analysis import fastest_build
from fonctions.monster_stats import completed_sets, monster_stats
from fonctions.runes import Rune

ROOT = Path(__file__).resolve().parents[1]


def test_flat_stats_scale_only_the_base():
    unit = dict(con=700, atk=1500, **{'def': 640}, spd=103, critical_rate=15, accuracy=0)
    stats = monster_stats(unit, {'ATQ%': 184, 'HP': 1500, 'HP%': 10, 'DEF': 160,
                                 'CRIT': 20, 'SPD': 212}, ['Swift'] * 4 + ['Blade'] * 2)
    assert stats['ATQ']['total'] == 4260
    assert stats['HP']['total'] == 13050
    assert stats['DEF']['total'] == 800
    assert stats['SPD']['total'] == 341
    assert stats['CRIT']['total'] == 47
    assert stats['ACC']['total'] == 0
    assert stats['DCC']['total'] is None
    assert monster_stats(unit, {'ATQ%': 184, 'ATQ': 125}, [])['ATQ']['total'] == 4385


def test_set_bonuses_and_missing_data():
    assert completed_sets(['Swift'] * 3 + ['Intangible', 'Will', 'Blade'])['Swift'] == 0
    assert completed_sets(['Swift'] * 3 + ['Intangible', 'Will', 'Will'])['Swift'] == 1
    stats = monster_stats({'hp': 10000, 'atk': 810}, {'ATQ': 100, 'ATQ%': 15},
                          ['Fatal'] * 4 + ['Energy'] * 2)
    assert stats['ATQ']['total'] == 1315 and stats['HP']['total'] == 11500
    assert stats['SPD']['total'] is None
    assert monster_stats({'con': 600}, {}, ['Energy'] * 6)['HP']['total'] == 13050
    assert monster_stats({'spd': 103}, {'SPD': 212}, ['Swift'] * 3)['SPD']['total'] == 315


@pytest.mark.parametrize('secondary', [None, 'Will'])
@pytest.mark.parametrize('base', [0, 103])
def test_free_sets_can_favour_a_slightly_slower_swift_build(export, secondary, base):
    data = Rune(export, {}).data_set
    data = data[data.rune_set.isin(['Swift', 'Will', 'Violent'])].copy()
    data['rune_set'] = data.rune_set.astype(str)
    data.loc[301, 'rune_set'] = 'Intangible'
    data['fourth_sub_value_total'] = data.rune_set.map({'Intangible': 33, 'Swift': 26, 'Violent': 32, 'Will': 30})
    data.loc[data.rune_slot == 2, 'fourth_sub_value_total'] = 0
    best, raw = fastest_build(data, None, secondary, base_speed=base)
    assert len(best) == 6 and best.index.is_unique
    selected = completed_sets(best.rune_set)
    assert bool(selected['Swift']) == bool(base)
    assert not secondary or selected['Will']
    candidates = []
    for rows in product(*(data[data.rune_slot == i].to_dict('records') for i in range(1, 7))):
        sets = completed_sets(row['rune_set'] for row in rows)
        if not secondary or sets['Will']:
            candidates.append(sum(row['fourth_sub_value_total'] for row in rows) + 42
                              + (26 if base and sets['Swift'] else 0))
    assert raw + (26 if base and selected['Swift'] else 0) == max(candidates)


@pytest.mark.parametrize('lang', ['Français', 'English'])
def test_monster_total_and_grind_target(lang, monkeypatch):
    monkeypatch.delenv('API_SQL', raising=False)
    app = AppTest.from_file(str(ROOT / 'scoring_runage.py'), default_timeout=30)
    app.session_state['translations_selected'] = lang
    app.run().button(key='explore_demo').click().run()
    app.switch_page('pages_streamlit/planning.py').run()
    app.selectbox(key='ui_plan_monster').set_value('unit_1').run()
    app.number_input(key='plan_total_speed').set_value(340).run()
    next(b for b in app.button if b.label in ('Rechercher le build', 'Search build')).click().run()
    assert not app.exception
    assert {'+212', '+25', '337 SPD', '340 SPD'} <= {m.value for m in app.metric}
    assert any('337' in w.value and '340' in w.value for w in app.warning)
    next(n for n in app.number_input if (n.key or '').startswith('sim_budget_')).set_value(2).run()
    assert '339 SPD' in [m.value for m in app.metric]
    app.selectbox(key='ui_plan_monster').set_value('unit_2').run()
    assert '341 SPD' in [m.value for m in app.metric]
    app.selectbox(key='ui_plan_monster').set_value('none').run()
    assert app.number_input(key='plan_speed').value == 215
    assert '+212 SPD' in [m.value for m in app.metric]
    app.selectbox(key='ui_plan_monster').set_value('manual').run()
    app.number_input(key='ui_plan_monster_base').set_value(101).run()
    assert '339 SPD' in [m.value for m in app.metric]
    app.selectbox(key='plan_primary').set_value('Violent').run()
    next(b for b in app.button if b.label in ('Rechercher le build', 'Search build')).click().run()
    assert not app.exception
    assert '313 SPD' in [m.value for m in app.metric]


def test_guided_filters_match_each_criterion_and_clear():
    app = AppTest.from_string("""
import streamlit as st
import pandas as pd
from fonctions.visualisation import filter_dataframe
st.session_state.langue = {'no_filter': 'Aucun filtre actif'}
df = pd.DataFrame({'Set': ['Swift', 'Swift', 'Will', 'Will'], 'Slot': [1, 2, 1, 3],
                   'efficience': [95.0, 110.0, 115.0, None]}, index=[4, 3, 2, 1])
st.dataframe(filter_dataframe(df))
""", default_timeout=30).run()
    fields = 'simple_filters_key_fields'
    app.multiselect(key=fields).set_value(['Set', 'efficience']).run()
    assert len(app.dataframe[0].value) == 4
    app.multiselect(key='simple_filters_key_Set').set_value(['Swift']).run()
    app.number_input(key='simple_filters_key_efficience_min').set_value(110.0).run()
    assert app.dataframe[0].value.index.tolist() == [3]
    app.number_input(key='simple_filters_key_efficience_max').set_value(100.0).run()
    assert app.warning and app.dataframe[0].value.empty
    app.button(key='simple_filters_key_clear').click().run()
    assert not app.exception and app.multiselect(key=fields).value == []
    assert len(app.dataframe[0].value) == 4
    app.multiselect(key=fields).set_value(['Slot', 'efficience']).run()
    app.multiselect(key='simple_filters_key_Slot').set_value(['1', '3']).run()
    assert app.dataframe[0].value.index.tolist() == [4, 2, 1]
    app.toggle(key='advanced_filters_key').set_value(True).run()
    assert not app.exception and len(app.dataframe[0].value) == 4


def test_guided_artifact_filters_with_two_different_types(monkeypatch):
    monkeypatch.delenv('API_SQL', raising=False)
    app = AppTest.from_file(str(ROOT / 'scoring_runage.py'), default_timeout=30)
    app.run().button(key='explore_demo').click().run()
    app.switch_page('pages_streamlit/inventaire_artefact.py').run()
    prefix = 'simple_filters_artifact_inventory_'
    app.multiselect(key=prefix + 'fields').set_value(['Type', 'efficience']).run()
    app.multiselect(key=prefix + 'Type').set_value(['ELEMENT']).run()
    app.number_input(key=prefix + 'efficience_min').set_value(118.0).run()
    assert not app.exception
    assert app.dataframe[0].value['Attribut'].tolist() == ['FEU']
    app.button(key=prefix + 'clear').click().run()
    assert len(app.dataframe[0].value) == 4
