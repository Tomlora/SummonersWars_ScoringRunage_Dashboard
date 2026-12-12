"""Deterministic finite-stock allocation and bounded exact build search."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from math import isfinite

import numpy as np
import pandas as pd

from fonctions.analysis import rune_speed, SUBS
from params.coef import coef_set


TIERS = (100, 110, 120)
PLAN_COLUMNS = ['id_rune', 'stat', 'craft_type', 'craft_type_id', 'quantity',
                'current_grind', 'max_grind', 'max_gain', 'target_total']


def next_tier(efficiency):
    return next((t for t in TIERS if efficiency < t), None)


def _points(efficiency, rune_set):
    return sum(efficiency >= t for t in TIERS) * coef_set.get(rune_set, 1)


def _project(row, replacements):
    """Use the original ratios, rounding once as in Rune.scoring_rune."""
    if not isfinite(row['efficiency']):
        return float('nan')
    ratio = 1.0
    if row['innate_type'] != 0:
        ratio += row['innate_value'] / row['innate_value_max']
    for sub in SUBS:
        stat = int(row[sub])
        grind = replacements.get(stat, row[sub + '_grinded_value'])
        ratio += (row[sub + '_value'] + grind) / row[sub + '_value_max']
    return float(np.round(ratio / 2.8 * 100, 2))


@dataclass(frozen=True)
class _Grind:
    rune: int
    stat: int
    item: tuple
    current: float
    maximum: int
    base: float
    gain: float

    @property
    def wildcard(self):
        return self.item[0] == 4


def _options(runes, row, rune_id, available, objective):
    ancient = str(row['qualité_original']).startswith('ANTIQUE')
    options = defaultdict(list)
    for sub in SUBS:
        stat = int(row[sub])
        if objective == 'speed' and stat != 8:
            continue
        value = row[sub + '_grinded_value']
        denominator = row[sub + '_value_max']
        if not isfinite(denominator) or denominator <= 0:
            continue
        for kind, code in available[stat]:
            if ancient != (kind == 6) or (kind != 4 and runes.set.get(code // 10000) != row['rune_set']):
                continue
            if code % 100 == 5:
                limits = runes.sub_max_lgd_antique if ancient else runes.sub_max_lgd
            else:
                limits = runes.sub_max_heroique_antique if ancient else runes.sub_max_heroique
            maximum = limits.get(stat, 0)
            if maximum > value:
                gain = (maximum - value) / denominator / 2.8 * 100
                options[stat].append(_Grind(rune_id, stat, (kind, code), value, maximum,
                                            row[sub + '_value'], gain))
    return options


def _score_bundles(row, options):
    """Each rune has at most four stats. Keep only bundles crossing a tier."""
    efficiency = row['efficiency']
    if not isfinite(efficiency) or efficiency >= TIERS[-1]:
        return
    before = _points(efficiency, row['rune_set'])
    # Equivalent regular and wildcard rolls share a maximum. Pick the actual
    # stone at reservation time, so one depleted set can still use a wildcard.
    choices = []
    for stones in options.values():
        maxima = defaultdict(list)
        for stone in sorted(stones, key=lambda x: (x.wildcard, x.item)):
            maxima[stone.maximum].append(stone)
        choices.append([None, *maxima.values()])
    for selection in product(*choices):
        bundle = [group for group in selection if group]
        if not bundle:
            continue
        after = _project(row, {group[0].stat: group[0].maximum for group in bundle})
        points = _points(after, row['rune_set']) - before
        if points > 0:
            yield points, bundle


def grind_plan(runes, items, locked=(), sets=(), slots=(), *, objective='efficiency',
               allowed_ids=None, budget=None):
    """Reserve shared stock for one scenario. Selection precedes display sorting."""
    if objective not in ('efficiency', 'speed', 'score'):
        raise ValueError('Unknown planning objective')
    stock = Counter()
    for item in items:
        if type(item.get('amount')) is not int or item['amount'] < 0:
            raise ValueError('Invalid craft quantity')
        if item.get('craft_type') in (2, 4, 6):
            stock[item['craft_type'], int(item['craft_type_id'])] += item['amount']
    available = defaultdict(list)
    for (kind, code), amount in stock.items():
        if amount and code % 100 in (4, 5):
            available[(code // 100) % 100].append((kind, code))

    # Weighted score per stone, then absolute score, then economy of wildcards.
    candidates = []
    data = runes.data
    if allowed_ids is not None:
        allowed = {int(i) for i in allowed_ids}
        data = data.loc[[int(i) in allowed for i in data.index]]
    if not available or data.empty:
        return pd.DataFrame(columns=PLAN_COLUMNS), stock
    for index, row in zip(data.index, data.to_dict('records')):
        rune_id = int(index)
        if rune_id in locked or (sets and row['rune_set'] not in sets) or (slots and int(row['rune_slot']) not in slots):
            continue
        options = _options(runes, row, rune_id, available, objective)
        if objective == 'score':
            for points, bundle in _score_bundles(row, options):
                key = (-points / len(bundle), -points, sum(g[0].wildcard for g in bundle),
                       sum(g[0].maximum for g in bundle), rune_id)
                candidates.append((key, bundle))
        else:
            for stones in options.values():
                for stone in stones:
                    key = (-stone.gain, stone.wildcard, rune_id, stone.stat, stone.item)
                    candidates.append((key, [[stone]]))

    used = set()
    rows = []
    for _, bundle in sorted(candidates, key=lambda c: c[0]):
        if budget is not None and len(rows) + len(bundle) > budget:
            continue
        # A score bundle is indivisible. Its groups use distinct statistics,
        # hence distinct item codes. Never spend a partial, ineffective bundle.
        selected = []
        for group in bundle:
            stone = next((s for s in group if stock[s.item] > 0), None)
            if stone is None or (stone.rune, None if objective == 'score' else stone.stat) in used:
                break
            selected.append(stone)
        else:
            for stone in selected:
                used.add((stone.rune, None if objective == 'score' else stone.stat))
                stock[stone.item] -= 1
                rows.append([str(stone.rune), runes.property[stone.stat], *stone.item, 1,
                             stone.current, stone.maximum, round(stone.gain, 4), stone.base + stone.maximum])
    return pd.DataFrame(rows, columns=PLAN_COLUMNS), stock


def plan_impacts(runes, plan):
    """One exact projected efficiency and score change per rune, never per stone."""
    codes = {label: code for code, label in runes.property.items()}
    rows = []
    for rid, group in plan.groupby('id_rune', sort=False):
        row = runes.data.loc[int(rid) if int(rid) in runes.data.index else rid]
        after = _project(row, {codes[s]: v for s, v in zip(group.stat, group.max_grind)})
        current = row.efficiency
        delta = _points(after, row.rune_set) - _points(current, row.rune_set)
        rows.append((int(rid), current, after, delta))
    return pd.DataFrame(rows, columns=['id_rune', 'current', 'projected', 'score_delta']).set_index('id_rune')


def simulate_speed(runes, items, build, excluded=(), budget=None):
    """A separate scenario restricted to the six runes of the current build."""
    plan, _ = grind_plan(runes, items, locked=set(excluded), allowed_ids=build.id_rune,
                         objective='speed', budget=budget)
    gains = {int(s.id_rune): s.max_grind - s.current_grind for s in plan.itertuples()}
    projected = build.assign(projected_spd=build.spd + build.id_rune.map(gains).fillna(0))
    return projected, plan


def rune_accuracy(data):
    result=pd.Series(0.0,index=data.index)
    for key in SUBS:
        result += data[f'{key}_value_total'].where(data[key].isin([12,'ACC']),0)
    for key in ('main','innate'):
        result += data[f'{key}_value'].where(data[f'{key}_type'].isin([12,'ACC']),0)
    return result


class SearchLimit(ValueError):
    pass


def constrained_build(data, primary, secondary=None, min_speed=0, min_accuracy=0,
                      locked=(), slot2_speed=True, max_states=100000):
    """Maximize actual rune SPD under rune-only minima and set constraints.

    Dynamic programming retains max speed for each (set counts, capped accuracy).
    A hard state budget raises explicitly; it never reports false infeasibility.
    """
    data=data.loc[~data.index.isin(locked)].copy()
    if min_accuracy == 0:
        from fonctions.analysis import fastest_build
        build,total=fastest_build(data,primary,secondary,slot2_speed)
        if total is None or total < min_speed:
            return pd.DataFrame(columns=['id_rune','rune_slot','rune_set','spd','acc'])
        build=build.reset_index()
        build['acc']=build.id_rune.map(rune_accuracy(data))
        return build[['id_rune','rune_slot','rune_set','spd','acc']]
    if secondary:
        data=data[data.rune_set.isin([primary,secondary,'Intangible'])]
    data['spd']=rune_speed(data)+data.main_value.where(data.main_type.isin([8,'SPD']),0)
    data['acc']=rune_accuracy(data)
    data['id_rune']=data.index
    if slot2_speed:
        data=data[(data.rune_slot.astype(int)!=2)|data.main_type.isin([8,'SPD'])]
    names=sorted(set(data.rune_set)); positions={name:i for i,name in enumerate(names)}
    states={(tuple(0 for _ in names),0):(0,[])}
    four={'Fatal','Swift','Rage','Despair','Vampire','Violent'}
    for slot in range(1,7):
        candidates=data[data.rune_slot.astype(int)==slot].sort_values(['spd','acc','id_rune'],ascending=[False,False,True])
        # Per-set Pareto frontier: a slower, no-more-accurate rune cannot help.
        frontier=[]
        for _,group in candidates.groupby('rune_set',observed=True):
            accuracy=-1
            for row in group.to_dict('records'):
                if row['acc'] > accuracy:
                    frontier.append(row); accuracy=row['acc']
        updated={}
        for (counts,acc),(speed,rows) in states.items():
            for row in frontier:
                changed=list(counts); changed[positions[row['rune_set']]]+=1
                if row['rune_set']=='Intangible' and changed[positions['Intangible']]>1:
                    continue
                key=(tuple(changed),min(min_accuracy,acc+row['acc']))
                total=speed+row['spd']
                if key not in updated or total>updated[key][0]:
                    updated[key]=(total,rows+[row])
                if len(updated)>max_states:
                    raise SearchLimit('Recherche trop large : réduisez les sets candidats / Search limit reached; narrow candidate sets')
        states=updated
    best=None
    for (counts,acc),(speed,rows) in states.items():
        if acc < min_accuracy or speed < min_speed:
            continue
        counts=dict(zip(names,counts))
        eligible=[name for name,n in counts.items() if name!='Intangible' and n%(4 if name in four else 2)==(3 if name in four else 1)]
        completed=eligible[0] if counts.get('Intangible',0)==1 and len(eligible)==1 else None
        if counts.get(primary,0)+int(completed==primary)<4:
            continue
        if secondary and counts.get(secondary,0)+int(completed==secondary)<(6 if secondary==primary else 2):
            continue
        if best is None or speed>best[0]:
            best=(speed,rows)
    columns=['id_rune','rune_slot','rune_set','spd','acc']
    return pd.DataFrame(best[1],columns=columns) if best else pd.DataFrame(columns=columns)
