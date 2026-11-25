"""Shared account, profile and friend screens."""

import html
import re
from functools import partial

import streamlit as st
from postgrest.exceptions import APIError
from supabase import create_client

from services import campus_profiles as profiles
from services.departments import DEPARTMENTS, department_name, search_label
from services.i18n import DEFAULT_LANGUAGE, LANGUAGES, course_title, current_language, translate, weekday
from services.schedule import DAY_ORDER, PERIOD_ORDER


@st.cache_resource
def get_profile_db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])


def load_current_profile():
    email = st.user.email.lower()
    try:
        db = get_profile_db()
    except (KeyError, FileNotFoundError):
        st.error(translate("找不到 SUPABASE_URL / SUPABASE_KEY，請檢查 .streamlit/secrets.toml 並重啟 Streamlit。"))
        st.stop()
    try:
        rows = db.table("profiles").select("*").eq("email", email).execute().data
    except Exception as exc:
        st.error(translate("讀取帳號失敗：{0}", exc))
        st.stop()
    return db, email, rows[0] if rows else None


def profile_schema_ready(profile):
    return all(field in profile for field in ("department", "avatar", "share_schedule"))


def initialize_language():
    state = st.session_state
    email = st.user.email.lower() if st.user.is_logged_in else None
    if state.get("interface_account") == email:
        return
    state.pop("language_onboarding", None)
    state["interface_language"] = DEFAULT_LANGUAGE
    if email is not None:
        _, _, profile = load_current_profile()
        saved = (profile or {}).get("preferred_language")
        if saved in LANGUAGES:
            state["interface_language"] = saved
        else:
            state["language_onboarding"] = profile["id"] if profile and "preferred_language" in profile else None
    state["interface_account"] = email


def choose_first_language():
    with st.container(key="login_card"):
        st.subheader("選擇語言 · Choose your language")
        st.caption("ဘာသာစကား ရွေးပါ · Pilih bahasa Anda")
        choice = st.selectbox(
            "Language", tuple(LANGUAGES), format_func=LANGUAGES.__getitem__,
            index=None, placeholder="繁體中文 · English · မြန်မာဘာသာ · Bahasa Indonesia",
            label_visibility="collapsed", filter_mode=None,
        )
        if st.button("繼續 · Continue · ဆက်လုပ်ရန် · Lanjut", type="primary", disabled=choice is None):
            profile_id = st.session_state["language_onboarding"]
            if profile_id is not None:
                try:
                    (get_profile_db().table("profiles").update({"preferred_language": choice})
                     .eq("id", profile_id).eq("email", st.session_state["interface_account"]).execute())
                except APIError:
                    st.error(translate("無法儲存個人檔案，請稍後再試。"))
                    st.stop()
            st.session_state["interface_language"] = choice
            st.session_state.pop("language_onboarding", None)
            st.rerun()


def edit_language(db, email, profile):
    with st.form("edit_language", border=False):
        choice = st.selectbox(
            translate("偏好語言"), tuple(LANGUAGES), index=tuple(LANGUAGES).index(current_language()),
            format_func=LANGUAGES.__getitem__, filter_mode=None, key="profile_language",
        )
        submitted = st.form_submit_button(translate("儲存語言偏好"))
    if not submitted or choice == current_language():
        return
    try:
        (db.table("profiles").update({"preferred_language": choice})
         .eq("id", profile["id"]).eq("email", email).execute())
    except APIError:
        st.error(translate("無法儲存語言偏好，請稍後再試。"))
        return
    st.session_state["interface_language"] = choice
    st.session_state["profile_notice"] = "已儲存語言偏好"
    st.rerun()


def edit_profile(db, email, current=None):
    creating = current is None
    current = current or {}
    with st.form("register_profile" if creating else "edit_profile"):
        name = st.text_input(translate("暱稱"), value=current.get("name") or (st.user.get("name") or "")[:20], max_chars=20)
        existing_department = current.get("department")
        options = list(DEPARTMENTS)
        if existing_department and existing_department not in DEPARTMENTS:
            options.insert(0, existing_department)
        department = st.selectbox(
            translate("系所"), options, index=options.index(existing_department) if existing_department else None,
            format_func=partial(search_label, language=current_language()), placeholder=translate("搜尋或選擇系所"),
            help=translate("可輸入中文或英文搜尋清大系所。"), key="profile_department",
        )
        friend_id = st.text_input(translate("好友 ID"), value=current.get("friend_code") or "", max_chars=20,
                                  help=translate("3 到 20 個英文字母、數字或底線，不分大小寫。"))
        upload = st.file_uploader(translate("更換頭像") if current.get("avatar") else translate("上傳頭像"),
                                  type=["jpg", "jpeg", "png", "webp"], max_upload_size=5)
        remove = bool(current.get("avatar")) and st.checkbox(translate("移除目前的頭像"))
        share = st.checkbox(translate("讓已確認的好友查看我的課表"), value=bool(current.get("share_schedule")))
        submitted = st.form_submit_button(translate("建立個人檔案") if creating else translate("儲存變更"),
                                           type="primary", width="stretch")
    if not submitted:
        return
    try:
        fields = profiles.profile_fields(name, department or "", friend_id)
        fields["share_schedule"] = share
        if creating:
            fields["preferred_language"] = current_language()
        if upload is not None:
            fields["avatar"] = profiles.avatar_from_upload(upload.getvalue())
        elif remove:
            fields["avatar"] = None
        if creating:
            db.table("profiles").insert({**fields, "email": email}).execute()
        else:
            db.table("profiles").update(fields).eq("id", current["id"]).eq("email", email).execute()
        st.session_state["profile_notice"] = "已儲存個人檔案"
        st.rerun()
    except ValueError as exc:
        st.error(translate(str(exc)))
    except APIError as exc:
        if exc.code == "23505":
            st.error(translate("這個好友 ID 已被使用。"))
        elif exc.code in {"PGRST204", "42703", "22001"}:
            st.error(translate("資料庫尚未完成個人檔案更新，暫時無法儲存。"))
        else:
            st.error(translate("無法儲存個人檔案，請稍後再試。"))


def show_avatar(profile, width=38):
    avatar = profiles.safe_avatar(profile.get("avatar"))
    initial = html.escape(str(profile.get("name") or "？")[0])
    content = f'<img src="{avatar}" alt="">' if avatar else initial
    st.markdown(f'<span class="profile-avatar" style="width:{width}px;height:{width}px">{content}</span>',
                unsafe_allow_html=True)


def _name_label(profile):
    return re.sub(r"([\\\[\]`*_~])", r"\\\1", str(profile.get("name") or translate("好友")))


def render_friends(db, current, profile_ready):
    my_id = current["id"]
    try:
        confirmed, incoming, outgoing = profiles.friend_connections(db, my_id)
        friends = profiles.profiles_by_id(db, confirmed | incoming, profile_ready)
    except APIError:
        st.error(translate("暫時無法載入好友。"))
        return

    selected = st.session_state.get("profile_friend_id")
    friend = friends.get(selected) if selected in confirmed else None
    if friend:
        if st.button(translate("← 好友列表"), key="back_to_friends"):
            st.session_state.pop("profile_friend_id", None)
            st.rerun()
        show_avatar(friend, width=64)
        st.text(friend["name"])
        st.text(translate("系所　{0}", department_name(friend.get("department")) or translate("尚未填寫")))
        st.subheader(translate("課表"))
        try:
            courses = profiles.friend_schedule(db, my_id, selected) if profile_ready else None
        except APIError:
            st.error(translate("課表暫時無法載入。"))
            return
        if courses is None:
            st.caption(translate("這位好友尚未開放課表。"))
        elif not courses:
            st.caption(translate("目前沒有課程。"))
        else:
            _render_schedule(courses)
        return

    if not confirmed:
        st.caption(translate("還沒有好友。"))
    for friend_id in sorted(confirmed & friends.keys(), key=lambda key: (friends[key]["name"], str(key))):
        friend = friends[friend_id]
        with st.container(key=f"friend_row_{friend_id}"):
            image, name = st.columns([1, 6], vertical_alignment="center")
            with image:
                show_avatar(friend)
            if name.button(_name_label(friend), key=f"open_friend_{friend_id}", width="stretch"):
                st.session_state["profile_friend_id"] = friend_id
                st.rerun()

    if incoming:
        st.markdown(translate("**好友邀請**"))
        for friend_id in sorted(incoming & friends.keys(), key=str):
            if st.button(translate("接受 {0} 的邀請", _name_label(friends[friend_id])), key=f"accept_friend_{friend_id}"):
                try:
                    profiles.accept_friend_request(db, my_id, friend_id)
                    st.rerun()
                except (ValueError, APIError):
                    st.error(translate("無法接受邀請，請稍後再試。"))
    if outgoing:
        st.caption(translate("{0} 份邀請等待對方確認", len(outgoing)))

    with st.expander(translate("加入好友")):
        st.text(translate("我的好友 ID　{0}", current['friend_code']))
        with st.form("send_friend_request"):
            raw_id = st.text_input(translate("對方的好友 ID"), max_chars=20)
            if st.form_submit_button(translate("送出邀請"), width="stretch"):
                try:
                    profiles.send_friend_request(db, my_id, raw_id)
                    st.session_state["friend_request_sent"] = True
                    st.rerun()
                except ValueError as exc:
                    st.error(translate(str(exc)))
                except APIError:
                    st.error(translate("邀請無法送出，請稍後再試。"))
        if st.session_state.pop("friend_request_sent", False):
            st.success(translate("已送出好友邀請。"))


def _render_schedule(courses):
    for day in DAY_ORDER:
        items = []
        for course in courses:
            periods = (course.get("course_time") or {}).get(day, [])
            known = [period for period in PERIOD_ORDER if period in periods]
            if known:
                items.append((PERIOD_ORDER.index(known[0]), ", ".join(known), course_title(course)))
        if items:
            st.markdown(f"**{weekday(day)}**")
            for _, periods, name in sorted(items):
                st.text(translate("第 {0} 節　{1}", periods, name))
