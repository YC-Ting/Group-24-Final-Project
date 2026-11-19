"""Profile and friend screens for the map menu."""

import html
import re

import streamlit as st
from postgrest.exceptions import APIError

from services import campus_profiles as profiles
from services.schedule import DAY_ORDER, PERIOD_ORDER


def edit_profile(db, email, current=None):
    creating = current is None
    current = current or {}
    with st.form("register_profile" if creating else "edit_profile"):
        name = st.text_input("暱稱", value=current.get("name") or (st.user.get("name") or "")[:20], max_chars=20)
        department = st.text_input("系所", value=current.get("department") or "", max_chars=40)
        friend_id = st.text_input("好友 ID", value=current.get("friend_code") or "", max_chars=20,
                                  help="3 到 20 個英文字母、數字或底線，不分大小寫。")
        upload = st.file_uploader("更換頭像" if current.get("avatar") else "上傳頭像",
                                  type=["jpg", "jpeg", "png", "webp"], max_upload_size=5)
        remove = bool(current.get("avatar")) and st.checkbox("移除目前的頭像")
        share = st.checkbox("讓已確認的好友查看我的課表", value=bool(current.get("share_schedule")))
        submitted = st.form_submit_button("建立個人檔案" if creating else "儲存變更",
                                           type="primary", width="stretch")
    if not submitted:
        return
    try:
        fields = profiles.profile_fields(name, department, friend_id)
        fields["share_schedule"] = share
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
        st.error(str(exc))
    except APIError as exc:
        if exc.code == "23505":
            st.error("這個好友 ID 已被使用。")
        elif exc.code in {"PGRST204", "42703", "22001"}:
            st.error("資料庫尚未完成個人檔案更新，暫時無法儲存。")
        else:
            st.error("無法儲存個人檔案，請稍後再試。")


def show_avatar(profile, width=38):
    avatar = profiles.safe_avatar(profile.get("avatar"))
    initial = html.escape(str(profile.get("name") or "？")[0])
    content = f'<img src="{avatar}" alt="">' if avatar else initial
    st.markdown(f'<span class="profile-avatar" style="width:{width}px;height:{width}px">{content}</span>',
                unsafe_allow_html=True)


def _name_label(profile):
    return re.sub(r"([\\\[\]`*_~])", r"\\\1", str(profile.get("name") or "好友"))


def render_friends(db, current, profile_ready):
    my_id = current["id"]
    st.subheader("好友")
    try:
        confirmed, incoming, outgoing = profiles.friend_connections(db, my_id)
        friends = profiles.profiles_by_id(db, confirmed | incoming, profile_ready)
    except APIError:
        st.error("暫時無法載入好友。")
        return

    selected = st.session_state.get("profile_friend_id")
    friend = friends.get(selected) if selected in confirmed else None
    if friend:
        if st.button("← 好友列表", key="back_to_friends"):
            st.session_state.pop("profile_friend_id", None)
            st.rerun()
        show_avatar(friend, width=64)
        st.text(friend["name"])
        st.text(f"系所　{friend.get('department') or '尚未填寫'}")
        st.subheader("課表")
        try:
            courses = profiles.friend_schedule(db, my_id, selected) if profile_ready else None
        except APIError:
            st.error("課表暫時無法載入。")
            return
        if courses is None:
            st.caption("這位好友尚未開放課表。")
        elif not courses:
            st.caption("目前沒有課程。")
        else:
            _render_schedule(courses)
        return

    if not confirmed:
        st.caption("還沒有好友。")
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
        st.markdown("**好友邀請**")
        for friend_id in sorted(incoming & friends.keys(), key=str):
            if st.button(f"接受 {_name_label(friends[friend_id])} 的邀請", key=f"accept_friend_{friend_id}"):
                try:
                    profiles.accept_friend_request(db, my_id, friend_id)
                    st.rerun()
                except (ValueError, APIError):
                    st.error("無法接受邀請，請稍後再試。")
    if outgoing:
        st.caption(f"{len(outgoing)} 份邀請等待對方確認")

    with st.expander("加入好友"):
        st.text(f"我的好友 ID　{current['friend_code']}")
        with st.form("send_friend_request"):
            raw_id = st.text_input("對方的好友 ID", max_chars=20)
            if st.form_submit_button("送出邀請", width="stretch"):
                try:
                    profiles.send_friend_request(db, my_id, raw_id)
                    st.session_state["friend_request_sent"] = True
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
                except APIError:
                    st.error("邀請無法送出，請稍後再試。")
        if st.session_state.pop("friend_request_sent", False):
            st.success("已送出好友邀請。")


def _render_schedule(courses):
    for day in DAY_ORDER:
        items = []
        for course in courses:
            periods = (course.get("course_time") or {}).get(day, [])
            known = [period for period in PERIOD_ORDER if period in periods]
            if known:
                items.append((PERIOD_ORDER.index(known[0]), "、".join(known), course["course_name"]))
        if items:
            st.markdown(f"**星期{day}**")
            for _, periods, name in sorted(items):
                st.text(f"第 {periods} 節　{name}")
