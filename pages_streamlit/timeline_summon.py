from fonctions.access import require_saved_page
require_saved_page()
import json
from html import escape
from urllib.parse import quote

import pandas as pd
import streamlit as st
from fonctions.widgets import button_selector

from fonctions.visuel import css
css()


def show_timeline(frame):
    events = []
    for row in frame.itertuples():
        date = row.Date_invocation
        event = {
            "start_date": {"year": date.year, "month": date.month, "day": date.day},
            "text": {
                "headline": escape(str(row.name)),
                "text": f"Invoqué le {date} <br> Élément : {escape(str(row.element))}",
            },
        }
        if pd.notna(row.image_filename) and row.image_filename:
            image = quote(str(row.image_filename), safe="")
            event["background"] = {"url": f"https://swarfarm.com/static/herders/images/monsters/{image}"}
        events.append(event)

    # Keep event data inside the script even when it contains HTML delimiters.
    data = json.dumps({"events": events}).replace("<", r"\u003c")
    cdn = "https://cdn.knightlab.com/libs/timeline3/latest"
    st.iframe(f"""<!doctype html>
        <link rel="stylesheet" href="{cdn}/css/timeline.css">
        <script src="{cdn}/js/timeline.js"></script>
        <body style="margin:0">
        <div id="timeline" style="height:100vh"></div>
        <script>new TL.Timeline("timeline", {data}, {{is_embed: true}});</script>
        </body>""", height=1000)


def timeline_page():

    df_mobs = st.session_state.df_mobs_name_all.copy()
    if df_mobs.empty or 'element_number' not in df_mobs:
        st.info('Aucune donnée d’invocation disponible / No summon data available.')
        return

    options = ['LD 5nat', '5nat']
    button_select = button_selector(options)

    selected = df_mobs['natural_stars'] == 5
    if button_select == 0:
        selected &= df_mobs['element_number'].isin([3, 4])
    df_filter = df_mobs.loc[selected].copy()
    df_filter['Date_invocation'] = pd.to_datetime(df_filter['Date_invocation'], errors='coerce')
    df_filter = df_filter.dropna(subset=['Date_invocation'])
    if df_filter.empty:
        st.info('Aucune invocation datée pour cette sélection / No dated summons for this selection.')
        return
    df_filter['Mois'] = df_filter['Date_invocation'].dt.month
    df_filter['Année'] = df_filter['Date_invocation'].dt.year
    show_timeline(df_filter)

    st.subheader('Tableau')

    col1, col2 = st.columns(2)

    df_filter['element'] = df_filter['element'].astype(str)
    df_filter['element_number'] = df_filter['element_number'].astype(str)

    with col1:
        st.dataframe(df_filter.pivot_table(index=['Année'], columns=['element'], values=['name'], aggfunc='count', fill_value=0), width='stretch')
    
    with col2:
        st.dataframe(df_filter.pivot_table(index=['Année', 'Mois'], columns=['element'], values=['name'], aggfunc='count', fill_value=0), width='stretch')
    




if 'submitted' in st.session_state:
    if st.session_state.submitted:    
        st.title('Historique Invocation')
        timeline_page()
    
    else:
        st.switch_page("pages_streamlit/upload.py")

else:
    st.switch_page("pages_streamlit/upload.py")
    
    
st.caption('Made by Tomlora :sunglasses:')
