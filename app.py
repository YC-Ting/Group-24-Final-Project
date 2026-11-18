"""Entry point for the map-first campus app."""

import streamlit as st

from services.ui import inject_app_css
from services.presence_runtime import track_presence


st.set_page_config(
    page_title="校園生活 · 好友地圖",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_app_css()
track_presence()

pages = [
    st.Page("pages/4_Map.py", title="好友地圖", icon="🗺️", default=True),
    st.Page("pages/1_Schedule.py", title="我的課表", icon="📅"),
    st.Page("pages/3_Commute.py", title="通勤資訊", icon="🚌"),
    st.Page("pages/2_Expense.py", title="活動分帳", icon="💰"),
]

st.navigation(pages, position="hidden").run()
