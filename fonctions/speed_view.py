"""Shared monster and set controls for Planning and Best speed."""
from os import environ

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from fonctions.gestion_bdd import lire_bdd_perso
from fonctions.journey import tr
from fonctions.monster_stats import FOUR_PIECE, TWO_PIECE, base_stat, completed_sets, swift_bonus


@st.cache_data(ttl=3600, show_spinner=False)
def reference_monsters():
    return lire_bdd_perso("""
        SELECT m.com2us_id, m.name, s.speed, m.image_filename
        FROM sw_ref_monsters m JOIN sw_ref_monsters_stats s ON m.id = s.id
        WHERE m.awaken_level = 1 AND m.natural_stars >= 3 AND s.speed > 0
        ORDER BY m.name, m.com2us_id
    """, index_col=None).T


def set_selectors(prefix):
    free = tr('Libre', 'Any')

    def label(name):
        return free if name == 'any' else name

    left, right = st.columns(2)
    primary = left.selectbox(tr('Set de 4', 'Four-piece set'), [*FOUR_PIECE, 'any'],
                             format_func=label, key=prefix + '_primary')
    secondary = right.selectbox(tr('Set de 2', 'Two-piece set'), ['any', *TWO_PIECE],
                                format_func=label, key=prefix + '_secondary')
    return (None if primary == 'any' else primary, None if secondary == 'any' else secondary)


def monster_selector(key, *, prefer_monster=False):
    data = st.session_state.data_json
    names = st.session_state.identification_monsters
    reference = st.session_state.swarfarm
    images = reference.set_index('com2us_id').image_filename.dropna().to_dict()
    choices = {}
    owned = set()
    for unit in data['unit_list']:
        speed = base_stat(unit, 'SPD')
        if speed:
            uid, species = unit['unit_id'], unit['unit_master_id']
            choices[f'unit_{uid}'] = (f'{names[uid]} · #{uid}', speed, images.get(species))
            owned.add((species, speed))
    choices = dict(sorted(choices.items(), key=lambda item: item[1][0].casefold()))
    if environ.get('API_SQL') and not data.get('_scoring_demo') and not reference.empty:
        try:
            for row in reference_monsters().itertuples(index=False):
                if (row.com2us_id, row.speed) not in owned:
                    choices[f'ref_{row.com2us_id}'] = (str(row.name), int(row.speed), row.image_filename)
        except SQLAlchemyError:
            st.caption(tr('Référentiel indisponible. Vous pouvez utiliser les monstres importés ou saisir la vitesse.',
                          'Reference unavailable. Use imported monsters or enter base speed.'))
    labels = {'none': tr('Runes seules', 'Runes only'),
              'manual': tr('Saisir une vitesse de base', 'Enter base speed')}
    labels.update({i: f'{name} · {speed} SPD' for i, (name, speed, _) in choices.items()})
    if st.session_state.get(key) not in labels:
        st.session_state[key] = next(iter(choices), 'none') if prefer_monster else 'none'
    selection, detail = st.columns([4, 1])
    selected = selection.selectbox(tr('Monstre à équiper', 'Monster to equip'), list(labels),
                                   format_func=labels.get, key=key)
    if selected == 'manual':
        return detail.number_input(tr('SPD de base', 'Base SPD'), 1, 300, 100, key=key + '_base')
    if selected == 'none':
        return 0
    _, speed, image = choices[selected]
    if pd.notna(image) and image:
        detail.image('https://swarfarm.com/static/herders/images/monsters/' + image, width=72)
    return speed


def speed_breakdown(base, build):
    """Use actual sets, including an unambiguous Intangible, even in free mode."""
    raw = int(build.spd.sum())
    bonus = swift_bonus(base) if completed_sets(build.rune_set)['Swift'] else 0
    if base:
        a, b, c, d = st.columns(4)
        a.metric(tr('Vitesse de base', 'Base speed'), base)
        b.metric(tr('Runes', 'Runes'), f'+{raw}')
        c.metric(tr('Bonus Swift', 'Swift bonus'), f'+{bonus}')
        d.metric(tr('Vitesse totale', 'Total speed'), f'{base + raw + bonus} SPD')
        if bonus and base % 4:
            exact = f'{base / 4:g}'
            st.caption(tr(f'Swift ajoute 25 % de la base, soit +{exact.replace(".", ",")} SPD. La fiche affiche +{bonus} après arrondi.',
                          f'Swift adds 25% of base speed, or +{exact} SPD. The stat sheet rounds this up to +{bonus}.'))
    return base + bonus
