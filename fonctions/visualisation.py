from fonctions.gestion_bdd import lire_bdd, lire_bdd_perso
import pandas as pd
import plotly.express as px
from fonctions.journey import tr
from pandas.api.types import is_bool_dtype, is_integer_dtype, is_numeric_dtype

import streamlit as st


def _load_pygwalker(df, config=''):
    from pygwalker.api.streamlit import StreamlitRenderer
    return StreamlitRenderer(df, spec=config, kernel_computation=True)

class _TableExplorer:
    def __init__(self, frame):
        self.frame = frame
    def explorer(self):
        st.info("Exploration sous forme de tableau / Table explorer")
        st.dataframe(self.frame, width="stretch")

def load_pygwalker(data, config=""):
    try:
        return _load_pygwalker(data, config)
    except (ImportError, AttributeError, TypeError, RuntimeError):
        return _TableExplorer(data)




def transformation_stats_visu(nom_table, joueur, distinct: bool = False, score='score_general', ascending=True):
    """Met en page les scorings d'un joueur.

    Parameters
    ----------
    nom_table : str
        nom de la table sql à lire
    joueur : str
        nom du joueur
    distinct : bool, optional
        prise en compte des doublons dans la table, by default False
    score : str, optional
        variable représentant les scores dans la table sql, by default 'score_general'

    Returns
    -------
    DataFrame
        _description_
    """
    # Lire la bdd
    if nom_table == 'sw_score':
        df_actuel : pd.DataFrame = lire_bdd_perso('''SELECT DISTINCT score_general, date, id_joueur, score_spd, score_arte, score_qual FROM sw_score WHERE id_joueur=:id''', index_col='id_joueur', params={'id':joueur})
    else:
        allowed = {'sw', 'sw_spd', 'sw_arte'}
        if nom_table not in allowed: raise ValueError('Unknown history table')
        df_actuel = lire_bdd_perso(f'SELECT {"DISTINCT " if distinct else ""}* FROM {nom_table} WHERE id=:id', index_col=None, params={'id':joueur})
    df_actuel = df_actuel.transpose()
    df_actuel.reset_index(inplace=True)

    # df_actuel.drop(['id'], axis=1, inplace=True) # inutile

    # Datetime
    df_actuel['date'] = pd.to_datetime(df_actuel['date'], format='%d/%m/%Y')
    df_actuel['date'] = df_actuel['date'].dt.strftime('%d/%m/%Y')

    # Sort les values

    if nom_table == 'sw':
        df_actuel.sort_values(by=['date', 'Set'], inplace=True)
        df_actuel = df_actuel[df_actuel['id'] == joueur]
        df_actuel.drop(['id', 'index'], axis=1, inplace=True)
        
    elif nom_table == 'sw_score':
        df_actuel.sort_values(by=['date'], inplace=True)
        # df_actuel.drop(['guilde'], axis=1, inplace=True)
    # df_actuel = df_actuel[df_actuel['Joueur'] == joueur]
        df_actuel = df_actuel[df_actuel['id_joueur'] == joueur]
        df_actuel.drop(['id_joueur'], axis=1, inplace=True)
        
    else:
        df_actuel.sort_values(by='date', inplace=True)
        # df_actuel.drop(['guilde'], axis=1, inplace=True)
    # df_actuel = df_actuel[df_actuel['Joueur'] == joueur]
        df_actuel = df_actuel[df_actuel['id'] == joueur]
        df_actuel.drop(['id', 'index'], axis=1, inplace=True)

    # DF final
    if nom_table == 'sw':
        df_actuel = pd.melt(df_actuel, id_vars=['date', 'Set'], value_vars=[
                            '100', '110', '120'], var_name='Palier', value_name='Nombre')
        df_actuel['datetime'] = pd.to_datetime(
            df_actuel['date'], format='%d/%m/%Y')
        df_actuel.sort_values(by=['datetime', 'Set', 'Palier'], inplace=True, ascending=[ascending, True, True])
        # df_actuel.drop(['datetime'], axis=1, inplace=True)
        
    elif nom_table == 'sw_arte':
        df_actuel = pd.melt(df_actuel, id_vars=['date', 'arte_type', 'type'], value_vars=[
                            '80', '85', '90', '95', '100+'], var_name='Palier', value_name='Nombre')
        df_actuel['datetime'] = pd.to_datetime(
            df_actuel['date'], format='%d/%m/%Y')
        df_actuel.sort_values(by=['datetime', 'arte_type', 'type'], inplace=True, ascending=[ascending, True, True])
        # df_actuel.drop(['datetime'], axis=1, inplace=True)
        
    elif nom_table == 'sw_spd':
        df_actuel = pd.melt(df_actuel, id_vars=['date', 'Set'], value_vars=[
                            '23-25', '26-28', '29-31', '32-35', '36+'], var_name='Palier', value_name='Nombre')
        df_actuel['datetime'] = pd.to_datetime(
            df_actuel['date'], format='%d/%m/%Y')
        df_actuel.sort_values(by=['datetime', 'Set', 'Palier'], inplace=True, ascending=[ascending, True, True])
        # df_actuel.drop(['datetime'], axis=1, inplace=True)
    else:
        # df_actuel = pd.pivot_table(df_actuel, 'score', index='date')
        df_actuel[score] = df_actuel[score].astype('int')
        df_actuel['datetime'] = pd.to_datetime(
            df_actuel['date'], format='%d/%m/%Y')
        df_actuel.sort_values(by=['datetime'], ascending=ascending, inplace=True)
        # df_actuel.drop(['datetime'], axis=1, inplace=True)

    return df_actuel


def plotline_evol_rune_visu(df, color='Set', text=None):
    """Crée un graphique montrant l'évolution des scorings.

    Parameters
    ----------
    df : DataFrame
        DataFrame contenant les scorings
    color : str, optional
        variable à différencier par des couleurs, by default 'Set'

    Returns
    -------
    Figure plotly
        Graphique montrant l'évolution du score en fonction de la date
    """
    fig = px.line(df, x="date", y="Nombre", color=color, markers=True, text=text)

    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='grey')
    fig.update_yaxes(showgrid=False)
    return fig


def filter_labels(columns):
    names = {
        'efficience': tr('Efficience (%)', 'Efficiency (%)'),
        'efficiency': tr('Efficience (%)', 'Efficiency (%)'),
        'Attribut': tr('Attribut', 'Attribute'), 'Equipé': tr('Équipé sur', 'Equipped on'),
        'main_type': tr('Statistique principale', 'Main stat'), 'level': tr('Niveau', 'Level'),
        'substat': tr('Sous-statistique', 'Substat'), 'max_value': tr('Maximum', 'Maximum'),
        'arte_type': 'Type', 'arte_attribut': tr('Attribut', 'Attribute'),
    }
    for i, sub in enumerate(('first_sub', 'second_sub', 'third_sub', 'fourth_sub'), 1):
        names[sub] = tr(f'Sous-statistique {i}', f'Substat {i}')
        names[sub + '_value'] = tr(f'Valeur de la sous-statistique {i}', f'Substat {i} value')
    return {col: names.get(col, str(col).replace('_', ' ')) for col in columns}


def _clear_simple_filters(prefix):
    for name in list(st.session_state):
        if name.startswith(prefix):
            del st.session_state[name]


def _simple_filters(df, key, field_picker):
    prefix = f'simple_filters_{key}_'
    labels = filter_labels(df.columns)
    fields = field_picker.multiselect(tr('Filtrer par', 'Filter by'), list(labels), format_func=labels.get,
                                      placeholder=tr('Choisissez un ou plusieurs critères', 'Choose one or more criteria'),
                                      key=prefix + 'fields')
    if not fields:
        return df
    mask = pd.Series(True, index=df.index)
    for field in fields:
        column, label = df[field], labels[field]
        widget = prefix + str(field)
        if is_numeric_dtype(column) and not is_bool_dtype(column) and field not in ('Slot', 'Étoiles', 'Stars'):
            left, right = st.columns(2)
            step = 1 if is_integer_dtype(column) else 0.1
            low = left.number_input(f'{label} · minimum', value=None, step=step, key=widget + '_min',
                                    placeholder=tr('Sans minimum', 'No minimum'))
            high = right.number_input(f'{label} · maximum', value=None, step=step, key=widget + '_max',
                                      placeholder=tr('Sans maximum', 'No maximum'))
            if low is not None:
                mask &= column.ge(low).fillna(False)
            if high is not None:
                mask &= column.le(high).fillna(False)
            if low is not None and high is not None and low > high:
                st.warning(tr(f'{label} — le minimum dépasse le maximum.',
                              f'{label} — minimum exceeds maximum.'))
        else:
            values = column.astype('string')
            choices = sorted(values.dropna().unique().tolist(), key=str.casefold)
            if len(choices) > 200:
                term = st.text_input(label, placeholder=tr('Contient…', 'Contains…'), key=widget).strip()
                if term:
                    mask &= values.str.contains(term, regex=False, case=False, na=False)
            else:
                selected = st.multiselect(label, choices, placeholder=tr('Toutes les valeurs', 'All values'),
                                          key=widget)
                if selected:
                    mask &= values.isin(selected)
    result = df.loc[mask]
    count, clear = st.columns([3, 1], vertical_alignment='center')
    count.caption(tr(f'Résultats affichés · {len(result)} sur {len(df)}', f'Showing {len(result)} of {len(df)} results'))
    clear.button(tr('Tout effacer', 'Clear all'), key=prefix + 'clear', width='stretch',
                 on_click=_clear_simple_filters, args=(prefix,))
    return result


def filter_dataframe(df: pd.DataFrame, key='key', nunique=50, type_number='float',
                     disabled=False, container=True) -> pd.DataFrame:
    """Start with plain criteria. Keep grouped conditions available on demand."""
    with st.container(border=container):
        picker, mode = st.columns([3, 1], vertical_alignment='bottom')
        advanced = mode.toggle(tr('Mode avancé', 'Advanced mode'), key='advanced_filters_' + key,
                               help=tr('Pour combiner des groupes de conditions avec « et » ou « ou ».',
                                       'Combine groups of conditions using “and” or “or”.'))
        if not advanced:
            return _simple_filters(df, key, picker)
        picker.markdown(tr('**Combiner des conditions**', '**Combine conditions**'))
        from fonctions.streamlit_filter_tree import condition_tree, config_from_dataframe
        query = condition_tree(config_from_dataframe(df), placeholder=st.session_state.langue['no_filter'],
                               min_height=100, key=key)
        return df.query(query)


def table_with_images(df: pd.DataFrame, url_columns):

    df_ = df.copy()

    @st.cache_data
    def _path_to_image_html(path):
        return '<img src="' + path + '" width="60" >'

    for column in url_columns:
        df_[column] = df_[column].apply(_path_to_image_html)

    return df_.to_html(escape=False)
