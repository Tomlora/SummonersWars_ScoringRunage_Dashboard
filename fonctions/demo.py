"""Offline sample built from the small regression fixture, never persisted."""
import json
from pathlib import Path

import pandas as pd


def demo_export():
    data = json.loads((Path(__file__).resolve().parents[1] / 'examples/demo.json').read_text(encoding='utf-8'))
    data['_scoring_demo'] = True
    data['wizard_info'].update(wizard_id=900000000000001, wizard_name='Aster · Démo')
    data['guild'] = {'guild_info': {'name': 'Solstice', 'guild_id': 0}}
    for rune in data['runes']:
        if rune['rune_id'] in (1301, 1501):
            # Two examples a legendary HP% grind can push above 120%.
            rune['sec_eff'][0][1] = 17
    for i, set_id in enumerate((3, 13), 1):
        equipped = [r for r in data['runes'] if r['set_id'] == set_id]
        data['runes'] = [r for r in data['runes'] if r['set_id'] != set_id]
        for rune in equipped:
            rune['occupied_id'] = i
        artifact = dict(rid=7000+i, type=1, attribute=i, occupied_id=i, unit_style=0, level=15,
                        pri_effect=[100, 1500], sec_effects=[[218, 1], [300, 10+i], [306, 12], [206, 11]])
        data['unit_list'].append({'unit_id': i, 'unit_master_id': 90000+i, 'class': 6,
                                  'unit_level': 40, 'spd': 100 if i == 1 else 103, 'con': 680,
                                  'atk': 825, 'def': 615, 'critical_rate': 15, 'critical_damage': 50,
                                  'resist': 15, 'accuracy': 0, 'runes': equipped, 'artifacts': [artifact]})
    data['artifacts'] = [
        dict(rid=7010+i, type=2, attribute=0, occupied_id=0, unit_style=i, level=15,
             pri_effect=[101, 100], sec_effects=[[400, 10+i], [404, 9], [407, 10], [219, 12]])
        for i in (1, 4)
    ]
    data['rune_craft_item_list'] = [
        dict(craft_type=2, craft_type_id=code, amount=count)
        for code, count in [(30805, 3), (130205, 1), (150205, 1), (100805, 1)]
    ]
    return data


def demo_reference():
    return pd.DataFrame([
        dict(com2us_id=90000+i, name=name, element=element, natural_stars=5, awaken_level=1)
        for i, name, element in [(1, 'Lyra', 'Water'), (2, 'Orionis', 'Fire')]
    ])
