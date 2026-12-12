"""Pure calculations shared by import, statistics and interactive pages."""
from __future__ import annotations

import pandas as pd
import numpy as np

SUBS = ('first_sub', 'second_sub', 'third_sub', 'fourth_sub')
SCORING_VERSION = '2026.10-v2'


def tier_counts(frame, value, edges, labels, keys=('rune_set',)):
    data = frame.loc[:, [*keys, value]].copy()
    data['tier'] = pd.cut(data[value], edges, labels=labels, right=False)
    counted = data.dropna(subset=['tier']).groupby([*keys, 'tier'], observed=True).size()
    if counted.empty:
        index = pd.Index([], name=keys[0]) if len(keys) == 1 else pd.MultiIndex.from_tuples([], names=keys)
        return pd.DataFrame(0, index=index, columns=labels, dtype='int64')
    return counted.unstack('tier', fill_value=0).reindex(columns=labels, fill_value=0).astype('int64')


def objective_counts(frame):
    counts = tier_counts(frame, 'efficiency', [100, 110, np.inf], [100, 110], ('rune_set', 'rune_slot'))
    return counts.rename_axis(columns='efficience').stack().rename('Quantité').reset_index()


def substat_table(data, properties):
    frames = []
    for sub in SUBS:
        part = data[['rune_set', 'rune_slot']].copy()
        part['id_rune'] = data.index
        part['substat'] = data[sub].map(lambda v: properties.get(v, v))
        part['value'] = pd.to_numeric(data[f'{sub}_value'], errors='coerce').fillna(0)
        part['grind'] = pd.to_numeric(data[f'{sub}_grinded_value'], errors='coerce').fillna(0)
        part['total'] = part['value'] + part['grind']
        frames.append(part)
    result = pd.concat(frames, ignore_index=True)
    return result[result['substat'].notna() & ~result['substat'].isin(['Aucun', 0])]


def best_substats(long, by_slot=False):
    keys = ['substat', 'rune_set'] + (['rune_slot'] if by_slot else [])
    columns = keys + ['max_value'] + ([] if by_slot else ['top5', 'top10', 'top15', 'top25']) + [str(i) for i in range(10, 0, -1)]
    rows = []
    for key, group in long.groupby(keys, observed=True, sort=True):
        values = np.sort(group['total'].to_numpy(dtype=float))[::-1]
        row = dict(zip(keys, key))
        row['max_value'] = values[0]
        if not by_slot:
            row.update({f'top{n}': float(values[:n].mean()) for n in (5, 10, 15, 25)})
        row.update({str(n): values[n-1] if len(values) >= n else np.nan for n in range(1, 11)})
        rows.append(row)
    return pd.DataFrame(rows, columns=columns).set_index('substat')


def rune_speed(data):
    result = pd.Series(0.0, index=data.index)
    for sub in SUBS:
        result += pd.to_numeric(data[f'{sub}_value_total'], errors='coerce').fillna(0).where(data[sub].isin([8, 'SPD']), 0)
    if 'innate_type' in data:
        result += pd.to_numeric(data['innate_value'], errors='coerce').fillna(0).where(data['innate_type'].isin([8, 'SPD']), 0)
    return result


def fastest_build(data, primary, secondary=None, slot2_speed=True, *, base_speed=0):
    """Maximise displayed speed, returning the six rows and their rune-only SPD."""
    from itertools import combinations
    from fonctions.monster_stats import set_size, swift_bonus

    columns = ['id_rune', 'rune_set', 'spd', 'main_type', 'main_value']
    empty = pd.DataFrame(columns=columns, index=pd.Index([], name='rune_slot'))
    if data.empty:
        return empty, None
    candidates = data.copy()
    candidates['id_rune'] = candidates.index
    candidates['spd'] = rune_speed(candidates)
    candidates['spd'] += pd.to_numeric(candidates['main_value'], errors='coerce').fillna(0).where(candidates['main_type'].isin([8, 'SPD']), 0)
    if slot2_speed:
        candidates = candidates[(candidates['rune_slot'].astype(int) != 2) | candidates['main_type'].isin([8, 'SPD'])]
    candidates = candidates.sort_values(['spd', 'id_rune'], ascending=[False, True])
    candidates = candidates.drop_duplicates(['rune_slot', 'rune_set'])
    required = {}
    if primary:
        required[primary] = 4
    if secondary:
        required[secondary] = required.get(secondary, 0) + 2

    # Process one set at a time. Even with both selectors free there are only
    # 64 occupied-slot masks, instead of a product of all six slot catalogues.
    groups = {}
    for name, group in candidates.groupby('rune_set', sort=False, observed=True):
        rows = group[['rune_slot', *columns]].to_dict('records')
        limit = 1 if name == 'Intangible' else len(rows)
        groups[name] = [
            (sum(1 << (int(r['rune_slot']) - 1) for r in subset), sum(r['spd'] for r in subset), subset)
            for size in range(limit, -1, -1) for subset in combinations(rows, size)
        ]
    if not required.keys() <= groups.keys():
        return empty, None

    # Try no substitution, then each useful completion by one Intangible.
    targets = [None]
    if 'Intangible' in groups:
        targets.extend(required)
        if base_speed and 'Swift' in groups and 'Swift' not in required:
            targets.append('Swift')
    best = None
    for target in targets:
        states = {0: (0, ())}
        for name in sorted(groups, key=lambda n: n not in required):
            updated = {}
            for mask, speed, rows in groups[name]:
                count = len(rows)
                if target and name == 'Intangible' and not count:
                    continue
                if target and name != 'Intangible':
                    # A second set missing one piece makes the substitution ambiguous.
                    if ((count + 1) % set_size(name) == 0) != (name == target):
                        continue
                count += int(name == target)
                if count < required.get(name, 0):
                    continue
                if name == 'Swift' and count >= 4:
                    speed += swift_bonus(base_speed)
                for used, (score, selected) in states.items():
                    if mask & used:
                        continue
                    key = mask | used
                    # Preserve the earlier set (required sets first) on equal speed.
                    if key not in updated or score + speed >= updated[key][0]:
                        updated[key] = (score + speed, selected + rows)
            states = updated
            if not states:
                break
        if 63 in states and (best is None or states[63][0] > best[0]):
            best = states[63]
    if best is None:
        return empty, None
    result = pd.DataFrame(best[1]).set_index('rune_slot').sort_index()[columns]
    return result, int(result.spd.sum())


def select_snapshots(data, score, mode='latest', identity='id'):
    """Keep all values and the date from the same observation, including ties."""
    frame = data.copy()
    if frame.empty:
        return frame
    frame['_date'] = pd.to_datetime(frame['date'], dayfirst=True, errors='coerce', format='mixed')
    ordering = ['_date', score] if mode == 'latest' else [score, '_date']
    frame = frame.sort_values(ordering, kind='stable', na_position='first')
    return frame.drop_duplicates(identity, keep='last').drop(columns='_date').sort_values(score, ascending=False, kind='stable')
