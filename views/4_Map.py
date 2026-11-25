import html

import streamlit as st

from services.i18n import activity_label, option_labeler, translate

from datetime import datetime, timezone, timedelta
from services import campus_profiles
from services.profile_ui import edit_profile, load_current_profile, profile_schema_ready
from services.campus_map_component import render_campus_map
from services.campus_bus import campus_bus_paths, campus_bus_stop_markers, load_campus_bus, now_tw, scheduled_campus_trips
from services.ubike import campus_bike_stations
from services.map_ui import fullscreen_map_url, inject_map_css, open_fullscreen_map
from services.ui import login_prompt, page_header
from services.presence_runtime import INVISIBLE, ONLINE, UPDATE_SECONDS


@st.cache_data
def map_bus_timetable():
    return load_campus_bus()

# 1) 還沒登入 → 顯示登入按鈕
if not st.user.is_logged_in:
    page_header("FRIEND MAP", "校園生活，從地圖開始", "看見朋友在哪裡，也找到今天要去的地方")
    login_prompt("一起探索清大", "登入後即可查看好友位置與校園 3D 地圖。")
    st.stop()

# 2) 已登入 → 用 email 找到自己的資料
db, email, me = load_current_profile()

# 3) 第一次登入 → 取暱稱建立資料
if me is None:
    page_header("FRIEND MAP", "建立你的校園名片", "朋友會在地圖上看到這個暱稱")
    with st.container(key="login_card"):
        edit_profile(db, email)
    st.stop()

my_id = me["id"]
profile_ready = profile_schema_ready(me)
inject_map_css()
open_fullscreen_map()

# ---------- 我的位置與狀態 ----------
def _save_share_mode():
    st.session_state["share_mode"] = st.session_state["_share_mode_control"]


def _save_activity_choice():
    st.session_state["activity_choice"] = st.session_state["_activity_choice_control"]


def _save_custom_activity():
    st.session_state["custom_activity"] = st.session_state["_custom_activity_control"]


def render_map_settings():
    state = st.session_state
    label = option_labeler()
    with st.container(key="map_settings"):
        st.markdown(translate("#### 位置分享"))
        state["_share_mode_control"] = state.get("share_mode", ONLINE)
        st.radio(translate("分享狀態"), (ONLINE, INVISIBLE), key="_share_mode_control",
                 horizontal=True, on_change=_save_share_mode, format_func=label)
        if state.get("share_mode", ONLINE) == ONLINE:
            if state.get("gps_error"):
                st.caption(translate("目前無法取得位置，地圖以清大為中心。"))
            elif state.get("last_gps"):
                st.caption(translate("位置每 15 秒更新 · 好友看到：{0}", activity_label(state.get("visible_activity", ONLINE))))
            else:
                st.caption(translate("等待定位權限，地圖先顯示清大。"))
            state.setdefault("_activity_choice_control", state.get("activity_choice", "自動判斷"))
            st.selectbox(
                translate("好友看到的狀態"), ("自動判斷", "只顯示在線", "自訂文字"),
                key="_activity_choice_control", on_change=_save_activity_choice, format_func=label,
            )
            if state.get("activity_choice") == "自訂文字":
                state.setdefault("_custom_activity_control", state.get("custom_activity", ""))
                st.text_input(
                    translate("自訂狀態"), key="_custom_activity_control", max_chars=30,
                    on_change=_save_custom_activity,
                )
        else:
            st.caption(translate("已暫停位置分享，地圖以清大為中心。"))

        st.divider()
        st.markdown(translate("#### 地圖顯示"))
        style = st.selectbox(translate("底圖樣式"), ("校園柔和", "街道細節", "夜間"), format_func=label, key="map_style")
        density = st.selectbox(translate("建築名稱"), ("精簡", "完整", "關閉"), format_func=label, key="map_label_density")
        st.page_link("views/3_Commute.py", label=translate("通勤資訊"), icon=":material/directions_bus:")
        if fullscreen_url := fullscreen_map_url():
            st.link_button(translate("全螢幕開啟地圖"), fullscreen_url, icon=":material/fullscreen:")
        return style, density


with st.container(key="map_topbar"):
    heading, locate = st.columns([4, 1], vertical_alignment="center")
    with heading:
        st.markdown(
            '<div class="campus-title">NTHU Friends</div>',
            unsafe_allow_html=True,
        )
    with locate:
        with st.popover(translate("設定"), icon=":material/settings:", help=translate("位置、活動與地圖設定"), width="stretch"):
            style_choice, label_density = render_map_settings()

# ---------- 好友狀態 ----------
def fetch_people():
    confirmed, _, _ = campus_profiles.friend_connections(db, my_id)
    ids = confirmed | {my_id}
    pres = db.table("presence").select("*").in_("user_id", list(ids)).execute().data
    profiles = campus_profiles.profiles_by_id(db, ids, profile_ready)

    people = []
    now = datetime.now(timezone.utc)
    for p in pres:
        if p.get("lat") is None or p.get("lon") is None:
            continue
        try:
            t = datetime.fromisoformat(p["updated_at"].replace("Z", "+00:00"))
            if now - t > timedelta(seconds=60):
                continue  # 超過一分鐘未更新，不再宣稱在線
            mins = int((now - t).total_seconds() // 60)
        except Exception:
            continue
        profile = profiles.get(p["user_id"], {})
        people.append({
            "id": p["user_id"],
            "name": profile.get("name") or translate("好友"),
            "avatar": campus_profiles.safe_avatar(profile.get("avatar")),
            "lat": p["lat"],
            "lon": p["lon"],
            "activity": activity_label(p.get("activity") or ""),
            "mins": mins,
            "is_me": p["user_id"] == my_id,
        })
    return people


@st.fragment(run_every=UPDATE_SECONDS)
def render_live_map():
    try:
        people = fetch_people()
        friend_count = sum(not person["is_me"] for person in people)
        legend = translate("{0} 位好友在地圖上", friend_count)
    except Exception:
        people = []
        legend = translate("好友狀態暫時無法更新")

    st.markdown(
        '<div class="campus-map-legend">'
        '<i class="legend-dot legend-friend"></i>'
        f'<span>{legend}</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    online = st.session_state.get("share_mode", ONLINE) == ONLINE
    if not online:
        people = [person for person in people if not person["is_me"]]
    timetable = map_bus_timetable()
    sample_time = now_tw()
    gps = st.session_state.get("last_gps") if online and not st.session_state.get("gps_error") else None
    if gps and 24.774 <= gps[0] <= 24.813 and 120.967 <= gps[1] <= 121.017:
        center = {"lat": gps[0], "lon": gps[1]}
        center_mode = "device"
    else:
        center = {"lat": 24.793, "lon": 120.994}
        center_mode = "campus"
    map_data = {
        "people": people,
        "center": center,
        "center_mode": center_mode,
        "online": online,
        "style": style_choice,
        "density": label_density,
        "bikes": [station for station in campus_bike_stations() if station["lng"] >= 120.981],
        "bus_trips": scheduled_campus_trips(sample_time, timetable, campus_bus_paths(), horizon_seconds=120),
        "server_time_ms": int(sample_time.timestamp() * 1000),
        "bus_stops": campus_bus_stop_markers(timetable),
    }
    with st.container(key="map_canvas"):
        map_event = render_campus_map(map_data)

    clicked_friend = getattr(map_event, "friend", None)
    if clicked_friend:
        st.session_state["selected_map_friend_id"] = clicked_friend
    selected_friend = next(
        (person for person in people if person["id"] == st.session_state.get("selected_map_friend_id") and not person["is_me"]),
        None,
    )
    if selected_friend:
        with st.container(key="friend_detail"):
            safe_name = html.escape(str(selected_friend["name"]))
            safe_initial = html.escape(str(selected_friend["name"])[:1] or "?")
            avatar = campus_profiles.safe_avatar(selected_friend.get("avatar"))
            avatar_markup = f'<img src="{avatar}" alt="">' if avatar else safe_initial
            safe_activity = html.escape(str(selected_friend.get("activity") or translate("沒有設定活動")))
            mins = int(selected_friend.get("mins") or 0)
            updated = html.escape(translate("{0} 分鐘前更新", mins))
            st.markdown(
                '<div class="friend-summary">'
                f'<div class="friend-avatar">{avatar_markup}</div>'
                '<div class="friend-copy">'
                f'<div class="friend-name">{safe_name}</div>'
                f'<div class="friend-activity">{safe_activity}</div>'
                f'<div class="friend-updated">{updated}</div>'
                '</div></div>',
                unsafe_allow_html=True,
            )


render_live_map()
