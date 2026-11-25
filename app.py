"""Entry point for the map-first campus app."""

import streamlit as st

from services.ui import bottom_navigation, inject_app_css
from services.i18n import translate
from services.profile_ui import choose_first_language, initialize_language
from services.presence_runtime import track_presence


st.set_page_config(
    page_title="NTHU Friends",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_app_css()
initialize_language()

pages = {
    "map": st.Page("views/4_Map.py", title="NTHU Friends", default=True),
    "schedule": st.Page("views/1_Schedule.py", title=translate("行事曆")),
    "expense": st.Page("views/2_Expense.py", title=translate("活動分帳")),
    "friends": st.Page("views/Friends.py", title=translate("好友"), url_path="friends"),
    "profile": st.Page("views/Profile.py", title=translate("個人檔案"), url_path="profile"),
    "commute": st.Page("views/3_Commute.py", title=translate("通勤資訊")),
}

current_page = st.navigation(list(pages.values()), position="hidden")
if "language_onboarding" in st.session_state:
    choose_first_language()
    st.stop()

track_presence()
bottom_navigation(pages, current_page)
current_page.run()
