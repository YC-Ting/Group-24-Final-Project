import streamlit as st

from services.i18n import translate

from services.profile_ui import load_current_profile, profile_schema_ready, render_friends
from services.ui import login_prompt, page_header


page_header("FRIENDS", "好友", "管理好友邀請，查看好友分享的課表")
if not st.user.is_logged_in:
    login_prompt("登入查看好友", "登入後即可新增好友與查看好友課表。")
    st.stop()

db, _, profile = load_current_profile()
if profile is None:
    st.page_link("views/Profile.py", label=translate("建立個人檔案"), icon=":material/person:")
    st.stop()

render_friends(db, profile, profile_schema_ready(profile))
