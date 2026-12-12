"""Regression cases for the desktop audit, with no production services."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from fonctions.demo import demo_export, demo_reference
from fonctions.equipment import compare_equipment
from fonctions.import_service import analyse_export, persist_analysis, publish_analysis, validate_export
from fonctions.planning import grind_plan, constrained_build, plan_impacts, simulate_speed, next_tier
from fonctions.runes import Rune
from fonctions.snapshots import snapshot
from fonctions.tasks import current_statuses, load_tasks, plan_target, task_statuses, save_tasks
from fonctions.workspace import settings, load_settings

ROOT = Path(__file__).resolve().parents[1]


def application():
    return AppTest.from_file(str(ROOT / 'scoring_runage.py'), default_timeout=30)


def check(app):
    assert not app.exception, [e.message for e in app.exception]
    assert not app.error, [e.value for e in app.error]


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    check(app)


@pytest.mark.parametrize('page', ['calculator', 'calculator_arte', 'dmg_add', 'use_arte'])
def test_fresh_calculators(page, monkeypatch):
    monkeypatch.delenv('API_SQL', raising=False)
    app = application().switch_page(f'pages_streamlit/{page}.py').run()
    check(app)
    assert app.session_state['translations_selected'] == 'Français'


def test_speed_simulation_conserves_inventory_and_original_build():
    data = demo_export()
    original = deepcopy(data)
    runes = Rune(data, {})
    build = constrained_build(runes.data_set, 'Swift')
    assert len(build) == 6 and build.spd.sum() == 212
    for budget in range(4):
        projected, plan = simulate_speed(runes, data['rune_craft_item_list'], build, budget=budget)
        assert projected.projected_spd.sum() == 212 + budget
        assert len(plan) == budget and set(plan.id_rune.astype(int)) <= set(build.id_rune)
        assert plan_impacts(runes, plan).score_delta.sum() == 0
    _, plan = simulate_speed(runes, data['rune_craft_item_list'], build, excluded=[301])
    assert plan.id_rune.tolist() == ['303','304','305']
    assert build.spd.sum() == 212 and 'projected_spd' not in build
    assert data == original


def test_score_objective_allocates_complete_bundle_and_uses_set_weights(export):
    # Both runes need both stones to reach 110. Use the higher weighted set.
    first = export['runes'][0]
    first['sec_eff'][0][1] = 4
    second = deepcopy(first)
    second.update(rune_id=1301, set_id=13)
    export['runes'] = [first, second]
    runes = Rune(export, {})
    stones = [dict(craft_type=4, craft_type_id=code, amount=1) for code in (990205,990405)]
    assert grind_plan(runes, stones[:1], objective='score')[0].empty
    plan, remaining = grind_plan(runes, stones, objective='score')
    assert len(plan) == 2 and set(plan.id_rune) == {'1301'}
    assert sum(remaining.values()) == 0
    assert plan_impacts(runes, plan).score_delta.to_dict() == {1301: 3}
    assert grind_plan(runes, stones, locked={1301}, objective='score')[0].id_rune.tolist() == ['301','301']
    assert grind_plan(runes, stones, objective='speed')[0].empty


def test_distinct_priorities_and_tiers():
    data = demo_export()
    runes = Rune(data, {})
    plans = {goal: grind_plan(runes, data['rune_craft_item_list'], objective=goal)[0]
             for goal in ['speed','efficiency','score']}
    assert len(plans['efficiency']) == 6
    assert plans['speed'].stat.tolist() == ['SPD'] * 4
    assert set(plans['score'].id_rune) == {'1301', '1501'}
    impacts = plan_impacts(runes, plans['score'])
    assert impacts.score_delta.sum() == 6
    assert impacts.loc[1301,'projected'] == 120.83
    assert [next_tier(v) for v in (99.9,100,109,110,120,float('nan'))] == [100,110,110,120,None,None]


def test_innate_and_strict_dominance_with_ties(export):
    runes = Rune(export, {}).data_set
    data = runes[runes.rune_slot == 1]
    assert len(compare_equipment(data, [('HP%',14)])[0]) == 4
    assert all(group.empty for group in compare_equipment(data, [('HP%',14)], innate=('ACC',8)))
    better, tied = compare_equipment(data, [('HP%',15)])
    assert better.empty and len(tied) == 4
    assert len(compare_equipment(data, [('HP%',15),('SPD',33)])[0]) == 4
    assert all(group.empty for group in compare_equipment(data, [('HP%',16),('SPD',33)]))
    export['runes'][0]['prefix_eff'] = [12,8]
    better, tied = compare_equipment(Rune(export, {}).data_set, [('HP%',15)], innate=('ACC',7))
    assert better.index.tolist() == [301] and tied.empty


def test_artifact_equal_and_better():
    result = analyse_export(validate_export(demo_export()), demo_reference())
    data = result['data_arte'].data_a
    better, tied = compare_equipment(data, [('DMG SUR FEU',11), ('RENFORCEMENT SPD',11)], artifact=True)
    assert better['index'].tolist() == [7002] and tied['index'].tolist() == [7001]


@pytest.mark.parametrize('lang', ['Français','English'])
def test_explore_demo_priorities_and_build(lang, monkeypatch):
    monkeypatch.delenv('API_SQL', raising=False)
    app = application()
    app.session_state['translations_selected'] = lang
    app.run().button(key='explore_demo').click().run()
    check(app)
    assert app.session_state['id_joueur'] is None
    assert len(app.session_state['df_mobs']) == 2
    assert len(app.session_state['data_arte'].data_a) == 4
    assert app.session_state['score'] == 99
    fr = lang == 'Français'
    # AppTest retains the initiating page hash across st.switch_page calls.
    # Match the page already rendered by the browser for the next interaction.
    app.switch_page('pages_streamlit/general.py')
    click(app, 'Calculer mes priorités' if fr else 'Find my priorities')
    assert len(app.session_state['_overview_plan'][1]) == 3
    click(app, 'Trouver un build' if fr else 'Find a build')
    app.switch_page('pages_streamlit/planning.py')
    click(app, 'Rechercher le build' if fr else 'Search build')
    assert any('212' in m.value and '215' in m.value for m in app.warning)
    assert '+215 SPD' in [m.value for m in app.metric]
    next(n for n in app.number_input if (n.key or '').startswith('sim_budget_')).set_value(2).run()
    check(app)
    assert '+214 SPD' in [m.value for m in app.metric]


def test_downloaded_demo_is_never_saved(monkeypatch):
    monkeypatch.setenv('API_SQL', 'not-an-actual-database')
    monkeypatch.setattr(st, 'file_uploader', lambda *args, **kwargs: BytesIO(json.dumps(demo_export()).encode()))
    app = application().run()
    assert app.checkbox(key='save_import').disabled
    app.button(key='upload_submit').click().run()
    check(app)
    assert app.session_state['id_joueur'] is None


def test_detail_stock_and_near_tier_controls(monkeypatch):
    monkeypatch.delenv('API_SQL', raising=False)
    app = application().run().button(key='explore_demo').click().run()
    app.switch_page('pages_streamlit/optimisation.py').run()
    click(app, "Lancer l'analyse")
    assert len(app.dataframe[0].value.columns) == 7
    assert not any(n.label == 'Page' for n in app.number_input)
    app.toggle(key='optimisation_show_details').set_value(True).run()
    check(app)
    table = app.dataframe[0].value
    assert table.loc[302, 'SPD'] == 0 and table.loc[302, 'SPD totale'] == 42
    app.toggle(key='optimisation_filter_stock').set_value(True).run()
    app.toggle(key='optimisation_filter_near').set_value(True).run()
    check(app)
    assert set(app.dataframe[0].value.index) == {1301,1501}


def test_plan_targets_legacy_notes_and_missing_runes(export):
    original = analyse_export(validate_export(export),pd.DataFrame())
    runes = original['data_rune']
    plan, _ = grind_plan(runes, [dict(craft_type=2,craft_type_id=30805,amount=1)])
    assert plan_target(plan,301) == 'SPD >= 35'
    tasks = pd.DataFrame({'stat_objectif':['SPD >= 35, HP% >= 15', 'Manual target', 'SPD >= 35', 'SPD >= 34'],
                          'fait':[False,False,False,True]}, index=[301,302,999,303])
    assert current_statuses(tasks,runes) == {301:'pending',999:'missing'}
    export['runes'][0]['sec_eff'][3][3] = 5
    after = snapshot(analyse_export(validate_export(export),pd.DataFrame()))
    assert task_statuses(tasks,after['runes'],runes.property) == {301:'reached',999:'missing'}


def test_shortcuts_and_planned_task_require_explicit_save(engine, export):
    export['rune_craft_item_list'] = [dict(craft_type=2,craft_type_id=30805,amount=1)]
    result = analyse_export(validate_export(export), pd.DataFrame())
    metadata,_ = persist_analysis(result)
    uid = metadata['id_joueur']
    save_tasks(uid, pd.DataFrame([dict(notes='keep',stat_to_replace='',stat_objectif='old',fait=False)],index=[301]))
    state = {}
    publish_analysis(state, result, metadata)
    app = application()
    for key,value in state.items():
        app.session_state[key] = value
    app.run().switch_page('pages_streamlit/general.py').run()
    app.multiselect(key='shortcut_picker').set_value(['optimisation','planning']).run()
    click(app, 'Appliquer les raccourcis')
    assert load_settings(uid)['shortcuts'] == ['optimisation','planning']
    app.switch_page('pages_streamlit/planning.py').run()
    app.button(key='target_ui_plan_rune').click().run()
    check(app)
    assert load_tasks(uid).loc[301,'stat_objectif'] == 'old'
    assert app.dataframe[0].value.loc[301,'stat_objectif'] == 'SPD >= 35'
    app.switch_page('pages_streamlit/todolist.py')
    click(app, 'Enregistrer les tâches affichées')
    saved = load_tasks(uid)
    assert saved.loc[301,'notes'] == 'keep'
    assert saved.loc[301,'stat_objectif'] == 'SPD >= 35'
    assert not saved.loc[301,'fait']
    export['runes'][0]['sec_eff'][3][3] = 5
    result = analyse_export(validate_export(export),pd.DataFrame())
    metadata,_ = persist_analysis(result)
    state = {}
    publish_analysis(state, result, metadata)
    app = application()
    for key,value in state.items():
        app.session_state[key] = value
    app.run().switch_page('pages_streamlit/import_changes.py').run()
    check(app)
    assert app.dataframe[0].value.iloc[0]['Avant'] == 'Encore à faire'
    assert app.dataframe[0].value.iloc[0]['Après'] == 'Objectif atteint'
    assert not load_tasks(uid).loc[301,'fait']
    with pytest.raises(ValueError):
        settings({'version':1, 'shortcuts':['a','b','c','d']})
