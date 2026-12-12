"""Stat sheet calculations for equipped runes, before combat bonuses."""
from collections import Counter
from math import ceil

FOUR_PIECE = ('Swift', 'Violent', 'Despair', 'Fatal', 'Rage', 'Vampire')
TWO_PIECE = ('Will', 'Focus', 'Energy', 'Guard', 'Blade', 'Endure', 'Nemesis', 'Shield',
             'Revenge', 'Destroy', 'Tolerance', 'Fight', 'Determination', 'Enhance', 'Accuracy', 'Seal')
# Team effects (e.g. Fight) apply in combat, not on the monster's stat sheet.
STAT_SETS = {'HP': ('Energy', 15), 'ATQ': ('Fatal', 35), 'DEF': ('Guard', 15),
             'SPD': ('Swift', 25), 'CRIT': ('Blade', 12), 'DCC': ('Rage', 40),
             'RES': ('Endure', 20), 'ACC': ('Focus', 20)}
BASE_KEYS = {'HP': 'con', 'ATQ': 'atk', 'DEF': 'def', 'SPD': 'spd', 'CRIT': 'critical_rate',
             'DCC': 'critical_damage', 'RES': 'resist', 'ACC': 'accuracy'}


def set_size(name):
    return 4 if name in FOUR_PIECE else 2


def completed_sets(sets):
    counts = Counter(sets)
    wild = counts.pop('Intangible', 0)
    # A single Intangible can only complete an unambiguous set.
    eligible = [name for name, count in counts.items() if (count + 1) % set_size(name) == 0]
    if wild == 1 and len(eligible) == 1:
        counts[eligible[0]] += 1
    return Counter({name: count // set_size(name) for name, count in counts.items()
                    if count >= set_size(name)})


def swift_bonus(base_speed):
    """Round up for the displayed stat, retaining the exact percentage until then."""
    return ceil(base_speed / 4)


def base_stat(unit, stat):
    field = BASE_KEYS[stat]
    value = unit.get(field)
    if stat == 'HP' and value is None:
        field, value = 'hp', unit.get('hp')
    try:
        value = int(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if value < 0 or (not value and stat in ('HP', 'ATQ', 'DEF', 'SPD')):
        return None
    return value * 15 if field == 'con' else value


def monster_stats(unit, runes, sets):
    """Show flat and percentage contributions separately; never scale flat stats."""
    active = completed_sets(sets)
    result = {}
    for stat, (name, amount) in STAT_SETS.items():
        base = base_stat(unit, stat)
        flat = int(runes.get(stat, 0))
        percent = int(runes.get(stat + '%', 0))
        bonus = active[name] * amount
        if stat in ('HP', 'ATQ', 'DEF'):
            gain = flat + ceil(base * (percent + bonus) / 100) if base is not None else None
        elif stat == 'SPD':
            gain = flat + (swift_bonus(base) if bonus else 0) if base is not None else None
        else:
            gain = flat + bonus
        total = base + gain if base is not None else None
        result[stat] = dict(base=base, flat=flat, percent=percent, set_bonus=bonus, gain=gain, total=total)
    return result
