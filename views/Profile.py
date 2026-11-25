import streamlit as st

from services.i18n import translate

from services.presence_runtime import logout_and_hide
from services.profile_ui import edit_language, edit_profile, load_current_profile, profile_schema_ready, show_avatar
from services.ui import login_prompt, page_header


page_header("PROFILE", "個人檔案", "編輯你的校園名片與課表分享設定")
if not st.user.is_logged_in:
    login_prompt("登入個人檔案", "登入後即可建立與編輯個人檔案。")
    st.stop()

db, email, profile = load_current_profile()
if notice := st.session_state.pop("profile_notice", None):
    st.success(translate(notice))
if profile is not None:
    show_avatar(profile, width=64)
    edit_language(db, email, profile)
if profile is None or profile_schema_ready(profile):
    edit_profile(db, email, profile)
else:
    st.info(translate("個人檔案功能正在等待資料庫更新。"))
st.button(translate("登出"), on_click=logout_and_hide)
