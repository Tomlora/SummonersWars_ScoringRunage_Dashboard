import streamlit as st
import pandas as pd

from fonctions.artefact import dict_arte_effect_english, dataframe_replace_to_english, max_sub_by_proc
from fonctions.widgets import selectbox


from fonctions.visuel import page_header
from fonctions.equipment import comparison_results
from fonctions.journey import tr


def criterion(n):
    language = st.session_state.translations_selected
    stat, rolls, value, limit = st.columns([3, 1, 1, 1])
    with stat:
        selected = selectbox(tr(f'Effet {n}', f'Effect {n}'), max_sub_by_proc(4, language), key=f'substat{n}')
    if selected is None:
        return None
    proc = rolls.number_input(tr('Procs', 'Rolls'), 0, 4, key=f'proc{n}')
    threshold = value.number_input(tr('Valeur', 'Value'), min_value=0.0, step=0.1, key=f'value{n}')
    maximum = round(max_sub_by_proc(proc, language)[selected], 2)
    limit.metric(tr('Maximum', 'Maximum'), maximum, delta=round(threshold-maximum, 2))
    return selected, threshold


def upgrade_a():
    
    # on identifie les monstres
            
    # on récupère les données        
    df_arte : pd.DataFrame = st.session_state.data_arte.data_a.copy()
    
    # on fusionne anciennes/nouvelles stats
    
    if st.session_state.translations_selected == 'English':
        df_arte['arte_attribut'] = df_arte['arte_attribut'].cat.rename_categories(dataframe_replace_to_english)
        
        for column in ['first_sub', 'second_sub', 'third_sub', 'fourth_sub']:
            df_arte[column] = df_arte[column].replace(dict_arte_effect_english)
                

    check_v8 = st.checkbox(st.session_state.langue['fusion_substat_arte_v8'], help=st.session_state.langue['fusion_substat_arte_v8_help'])
    
    if check_v8:
        if st.session_state.translations_selected == 'Français':
            df_arte[['first_sub', 'second_sub', 'third_sub', 'fourth_sub']] = df_arte[['first_sub', 'second_sub', 'third_sub', 'fourth_sub']].replace({'RENFORCEMENT ATK' : 'RENFORCEMENT ATK/DEF', 
                                                                                                                                                'RENFORCEMENT DEF' : 'RENFORCEMENT ATK/DEF',
                                                                                                                                                'CRIT DMG S3' : 'CRIT DMG S3/S4',
                                                                                                                                                'CRIT DMG S4' : 'CRIT DMG S3/S4',
                                                                                                                                                'REVENGE' : 'REVENGE ET COOP',
                                                                                                                                                'COOP DMG' : 'REVENGE ET COOP',})
        
        elif st.session_state.translations_selected == 'English':

            df_arte[['first_sub', 'second_sub', 'third_sub', 'fourth_sub']] = df_arte[['first_sub', 'second_sub', 'third_sub', 'fourth_sub']].replace({'ATK Increased' : 'ATK/DEF Increased', 
                                                                                                                                                    'DEF Increased' : 'ATK/DEF Increased',
                                                                                                                                                    'CRIT DMG S3' : 'CRIT DMG S3/S4',
                                                                                                                                                    'CRIT DMG S4' : 'CRIT DMG S3/S4',
                                                                                                                                                    'REVENGE' : 'REVENGE AND COOP',
                                                                                                                                                    'COOP DMG' : 'REVENGE AND COOP',})            
            
    list_type = df_arte['arte_type'].unique().tolist()
    
        
    list_type.sort()     
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        
        set_selected = selectbox('Type', options=list_type, key='type_arte_upgrade')
        
        if set_selected != None:
            df_arte = df_arte[df_arte['arte_type'] == set_selected]
    
    with col2:
        
        list_attribut = df_arte['arte_attribut'].unique().tolist()
            
        slot_selected = selectbox(tr('Attribut', 'Attribute'), options=list_attribut, key='attribut_arte_upgrade')
        
        if slot_selected != None:
            df_arte = df_arte[df_arte['arte_attribut'] == slot_selected]


    with col3:
        
        list_main_type = df_arte['main_type'].unique().tolist()
        main_type_selected = selectbox(tr('Principale', 'Main stat'), options=list_main_type, key='maintype_arte_upgrade')
        
        if main_type_selected != None:
            df_arte = df_arte[df_arte['main_type'] == main_type_selected]
        

    criteria = [term for n in range(1, 5) if (term := criterion(n))]
    comparison_results(df_arte, criteria, artifact=True)


page_header(tr('Comparer un artéfact', 'Compare an artifact'),
            tr('Un artéfact supérieur atteint tous les seuils et en dépasse au moins un.',
               'A better artifact meets every threshold and exceeds at least one.'))
upgrade_a()
