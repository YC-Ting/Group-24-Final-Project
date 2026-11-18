import base64
import html
import io
import os
import random
import string
from datetime import datetime, timezone, timedelta
import time
import requests

import pydeck as pdk
import streamlit as st

from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont
from streamlit_autorefresh import st_autorefresh
from supabase import create_client
from services.buildings import get_buildings
from services.map_ui import inject_map_css
from services.ui import login_prompt, page_header
from services.presence_runtime import INVISIBLE, ONLINE, UPDATE_SECONDS, logout_and_hide, toggle_share_mode

# ---------- 設定 ----------
try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
except Exception:
    st.error("找不到 SUPABASE_URL / SUPABASE_KEY，請檢查 .streamlit/secrets.toml 並重啟 Streamlit。")
    st.stop()

try:
    MAPTILER_KEY = str(st.secrets["MAPTILER_KEY"]).strip()
except Exception:
    MAPTILER_KEY = ""


@st.cache_resource
def get_db():
    return create_client(SUPABASE_URL, SUPABASE_KEY)


db = get_db()

# ---------- 標籤圖片（用 PIL 畫，字體清晰） ----------
BOLD_FONTS = [
    "C:/Windows/Fonts/msjhbd.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]
def find_font(paths, size):
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


@st.cache_data(show_spinner=False)
def make_label(name, is_me):
    """Draw a compact marker; activity details live in the selected-friend card."""
    scale = 2
    font = find_font(BOLD_FONTS, 13 * scale)
    initial_font = find_font(BOLD_FONTS, 15 * scale)
    name = name[:8]
    accent = (53, 111, 210, 255) if is_me else (23, 107, 88, 255)
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    text_width = draw.textlength(name, font=font)
    width = int(text_width + 59 * scale)
    height = 46 * scale
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (2 * scale, 2 * scale, width - 2 * scale, height - 5 * scale),
        radius=19 * scale,
        fill=(255, 255, 255, 250),
        outline=(220, 232, 223, 255),
        width=2,
    )
    draw.ellipse((6 * scale, 6 * scale, 38 * scale, 38 * scale), fill=accent)
    initial = "我" if is_me else (name[:1] or "友")
    initial_width = draw.textlength(initial, font=initial_font)
    draw.text(((44 * scale - initial_width) / 2, 11 * scale), initial, font=initial_font, fill="white")
    draw.text((44 * scale, 12 * scale), name, font=font, fill=(24, 53, 47, 255))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return uri, width, height


# ---------- 帳號 ----------
def make_code():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def get_profile(email):
    try:
        res = db.table("profiles").select("*").eq("email", email).execute()
        return res.data[0] if res.data else None
    except Exception as e:
        st.error(f"讀取帳號失敗：{e}")
        st.stop()


def create_profile(name, email):
    last = None
    for _ in range(5):
        try:
            res = db.table("profiles").insert(
                {"name": name, "email": email, "friend_code": make_code()}
            ).execute()
            return res.data[0]
        except Exception as e:
            last = e
    st.error(f"建立帳號失敗：{last}")
    st.stop()


# 1) 還沒登入 → 顯示登入按鈕
if not st.user.is_logged_in:
    page_header("FRIEND MAP", "校園生活，從地圖開始", "看見朋友在哪裡，也找到今天要去的地方")
    login_prompt("一起探索清大", "登入後即可查看好友位置與校園 3D 地圖。")
    st.stop()

# 2) 已登入 → 用 email 找到自己的資料
email = st.user.email.lower()
me = get_profile(email)

# 3) 第一次登入 → 取暱稱建立資料
if me is None:
    page_header("FRIEND MAP", "建立你的校園名片", "朋友會在地圖上看到這個暱稱")
    with st.container(key="login_card"):
        nick = st.text_input("暱稱", value=st.user.get("name", "") or "", max_chars=12)
        if st.button("開始使用", type="primary", width="stretch") and nick.strip():
            create_profile(nick.strip(), email)
            st.rerun()
    st.stop()

my_id = me["id"]
inject_map_css()
if st.session_state.get("share_mode") == INVISIBLE:
    st_autorefresh(interval=UPDATE_SECONDS * 1000, key="friend_refresh")
st.session_state.setdefault("map_menu_open", False)
st.session_state.setdefault("map_menu_view", "main")

# ---------- 我的位置與狀態 ----------
def _save_share_mode():
    st.session_state["share_mode"] = st.session_state["_share_mode_control"]


def _save_activity_choice():
    st.session_state["activity_choice"] = st.session_state["_activity_choice_control"]


def _save_custom_activity():
    st.session_state["custom_activity"] = st.session_state["_custom_activity_control"]


def _save_match_radius():
    st.session_state["match_radius_m"] = st.session_state["_match_radius_control"]


def render_presence_controls():
    state = st.session_state
    st.subheader("我的位置與狀態")
    state.setdefault("_share_mode_control", state.get("share_mode", ONLINE))
    st.radio(
        "分享狀態", (ONLINE, INVISIBLE), key="_share_mode_control",
        horizontal=True, on_change=_save_share_mode,
    )
    if state.get("share_mode") == ONLINE:
        gps = state.get("last_gps")
        if state.get("gps_error"):
            st.warning(f"定位失敗：{state['gps_error']}")
        elif gps:
            accuracy = state.get("last_gps_accuracy")
            detail = f" · 誤差約 {accuracy:.0f} 公尺" if accuracy is not None else ""
            st.success(f"目前位置已分享{detail}")
            st.caption(f"好友看到：{state.get('visible_activity', ONLINE)}")
        else:
            st.info("正在取得位置，請允許瀏覽器使用 GPS。")
        st.caption("保持網頁開啟時約每 15 秒更新；切到本站其他頁面仍會繼續。手機鎖屏後可能暫停。")

        state.setdefault("_activity_choice_control", state.get("activity_choice", "自動判斷"))
        st.selectbox(
            "在線狀態文字", ("自動判斷", "只顯示在線", "自訂文字"),
            key="_activity_choice_control", on_change=_save_activity_choice,
        )
        if state.get("activity_choice") == "自訂文字":
            state.setdefault("_custom_activity_control", state.get("custom_activity", ""))
            st.text_input(
                "自訂狀態", key="_custom_activity_control", max_chars=30,
                on_change=_save_custom_activity,
            )
        elif state.get("activity_choice") == "自動判斷":
            state.setdefault("_match_radius_control", state.get("match_radius_m", 80))
            st.slider(
                "位置比對容許距離（公尺）", 30, 150, step=10,
                key="_match_radius_control", on_change=_save_match_radius,
            )
            st.caption("只在課程時間與教室位置都吻合時顯示課名；圖書館與宿舍也依位置判斷。")
    else:
        st.info("隱身中：已停止定位，並移除好友地圖上的位置。")

    with st.expander("地圖顯示設定"):
        gps = state.get("last_gps") if state.get("share_mode") == ONLINE else None
        follow = st.toggle("地圖跟隨我的位置", value=True, disabled=not bool(gps))
        if follow and gps:
            lat, lon = gps
        else:
            c1, c2 = st.columns(2)
            lat = c1.number_input("地圖中心緯度", value=24.793, format="%.5f")
            lon = c2.number_input("地圖中心經度", value=120.994, format="%.5f")
        st.caption("地圖中心座標只影響瀏覽畫面，不會作為分享位置。")
        radius = st.slider("建築範圍（公尺）", 200, 1000, 500, 100)
        style_options = ["Carto 淺色", "Carto 深色", "無底圖（只看建築）"]
        if MAPTILER_KEY:
            style_options.append("MapTiler streets")
        style_choice = st.selectbox("地圖樣式", style_options)
    return lat, lon, radius, style_choice


with st.container(key="map_topbar"):
    heading, locate = st.columns([4, 1], vertical_alignment="center")
    with heading:
        st.markdown(
            '<div class="campus-title">好友地圖</div>'
            f'<div class="campus-subtitle">清大校園 · {"在線 · 15 秒更新" if st.session_state.get("share_mode") == ONLINE else "隱身中"}</div>',
            unsafe_allow_html=True,
        )
    with locate:
        with st.popover("⌖", help="位置、活動與地圖設定", width="stretch"):
            lat, lon, radius, style_choice = render_presence_controls()

# ---------- 建築資料 ----------
base_buildings, building_status = get_buildings(lat, lon, radius)
if building_status == "loading":
    st.markdown(
        '<div class="campus-building-status">建築物在背景載入中，地圖可先操作</div>',
        unsafe_allow_html=True,
    )
elif building_status == "unavailable":
    st.markdown(
        '<div class="campus-building-status">暫時無法取得此區建築資料，稍後會自動重試</div>',
        unsafe_allow_html=True,
    )


# ---------- 好友狀態 ----------
def fetch_people():
    fr = db.table("friendships").select("friend_id").eq("user_id", my_id).execute().data
    ids = [r["friend_id"] for r in fr] + [my_id]
    pres = db.table("presence").select("*").in_("user_id", ids).execute().data
    profs = db.table("profiles").select("id,name").in_("id", ids).execute().data
    names = {p["id"]: p["name"] for p in profs}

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
        people.append({
            "id": p["user_id"],
            "name": names.get(p["user_id"], "?"),
            "lat": p["lat"],
            "lon": p["lon"],
            "activity": p.get("activity") or "",
            "mins": mins,
            "is_me": p["user_id"] == my_id,
        })
    return people, len(fr)


try:
    people, friend_count = fetch_people()
except Exception as e:
    people, friend_count = [], 0
    st.warning(f"讀取好友狀態失敗：{e}")

st.markdown(
    '<div class="campus-map-legend">'
    f'<span class="legend-count">{sum(not person["is_me"] for person in people)} 位好友在地圖上</span>'
    '<span><i class="legend-dot legend-me"></i>我</span>'
    '<span><i class="legend-dot legend-friend"></i>好友</span>'
    '<span><i class="legend-block"></i>建築</span>'
    '</div>',
    unsafe_allow_html=True,
)


# ---------- 判斷誰在哪棟建築 ----------
def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi:
            inside = not inside
        j = i
    return inside


occupants = {}  # 建築索引 -> 人
for person in people:
    for idx, b in enumerate(base_buildings):
        if point_in_poly(person["lon"], person["lat"], b["polygon"]):
            occupants.setdefault(idx, []).append(person)
            break

# ---------- 建築、圓點、標籤 ----------
buildings = []
person_z = {}  # 人的 id -> 圓點高度（在建築內就放在屋頂）
for idx, b in enumerate(base_buildings):
    occ = occupants.get(idx)
    color = [52, 135, 106, 225] if occ else [181, 203, 188, 205]
    buildings.append({
        "polygon": b["polygon"],
        "h": b["h"],
        "color": color,
        "occupants": "、".join(o["name"] for o in occ) if occ else "（無人）",
        "tooltip": f"在這裡：{'、'.join(o['name'] for o in occ) if occ else '無人'}\n高度：{b['h']:g} 公尺",
    })
    for o in occ or []:
        person_z[o["id"]] = b["h"]

labels = []
stack = {}  # 同一個位置有多人時，標籤往上疊
for o in people:
    z = person_z.get(o["id"], 0) + 2
    key = (round(o["lat"], 5), round(o["lon"], 5))
    k = stack.get(key, 0)
    stack[key] = k + 1

    uri, W, H = make_label(o["name"], o["is_me"])
    labels.append({
        "id": o["id"],
        "name": o["name"],
        "activity": o["activity"],
        "mins": o["mins"],
        "is_me": o["is_me"],
        "position": [o["lon"], o["lat"], z],
        "tooltip": f"{o['name']} · {o['activity']}\n{o['mins']} 分鐘前更新",
        "icon_data": {
            "url": uri,
            "width": W,
            "height": H,
            # anchorY 超過圖片高度 = 圖片往上飄；同位置多人時依序往上疊
            "anchorY": H + 12 + k * (H + 10),
        },
        "size": H / 2,  # 螢幕上的顯示高度（像素）；想放大就乘以 1.3、1.5
    })

# ---------- 地圖 ----------
if style_choice == "Carto 淺色":
    map_style = "light"
elif style_choice == "Carto 深色":
    map_style = "dark"
elif style_choice == "MapTiler streets":
    map_style = f"https://api.maptiler.com/maps/streets-v2/style.json?key={MAPTILER_KEY}"
else:
    map_style = None

layers = [
    pdk.Layer(
        "PolygonLayer",
        id="buildings",
        data=buildings,
        get_polygon="polygon",
        get_elevation="h",
        extruded=True,
        wireframe=False,
        opacity=0.78,
        get_fill_color="color",
        get_line_color=[112, 144, 123, 160],
        pickable=True,
    ),
    pdk.Layer(
        "IconLayer",
        id="friend-labels",
        data=labels,
        get_icon="icon_data",
        get_position="position",
        get_size="size",
        pickable=True,
        parameters={"depthTest": False},
    ),
]

view_state = pdk.ViewState(latitude=lat, longitude=lon, zoom=16.8, pitch=44, bearing=-10)

with st.container(key="map_canvas"):
    map_event = st.pydeck_chart(
        pdk.Deck(
            layers=layers,
            initial_view_state=view_state,
            map_style=map_style,
            tooltip={
                "text": "{tooltip}",
                "style": {"backgroundColor": "#18352f", "color": "#ffffff", "borderRadius": "10px"},
            },
        ),
        width="stretch",
        height=760,
        key="campus_3d_map",
        on_select="rerun",
        selection_mode="single-object",
        alt="清大校園 3D 地圖，顯示立體建築與好友位置",
    )

selected = map_event.selection.objects.get("friend-labels", [])
selected_friend = selected[0] if selected and not selected[0].get("is_me") else None


def close_map_menu():
    st.session_state["map_menu_open"] = False
    st.session_state["map_menu_view"] = "main"


if st.session_state["map_menu_open"]:
    st.markdown('<div class="campus-map-scrim"></div>', unsafe_allow_html=True)
    with st.container(key="map_menu"):
        if st.session_state["map_menu_view"] == "friends":
            st.subheader("好友設定")
            st.caption(f"👤 {me['name']} · 已有 {friend_count} 位好友")
            st.write("你的好友代碼")
            st.code(me["friend_code"])
            code_in = st.text_input("輸入對方的好友代碼", key="friend_code_input").strip().upper()
            if st.button("加入好友", key="add_friend") and code_in:
                res = db.table("profiles").select("id,name").eq("friend_code", code_in).execute()
                if not res.data:
                    st.error("找不到這個代碼")
                elif res.data[0]["id"] == my_id:
                    st.warning("不能加自己")
                else:
                    fid = res.data[0]["id"]
                    db.table("friendships").upsert([
                        {"user_id": my_id, "friend_id": fid},
                        {"user_id": fid, "friend_id": my_id},
                    ]).execute()
                    st.success(f"已加入 {res.data[0]['name']}")
            with st.container(key="menu_close"):
                if st.button("← 返回功能選單", width="stretch"):
                    st.session_state["map_menu_view"] = "main"
                    st.rerun()
            st.button("登出", on_click=logout_and_hide)
        else:
            st.subheader("你想做什麼？")
            st.caption("其他功能從這裡開啟，地圖留在原位")
            with st.container(key="menu_tiles"):
                row1 = st.columns(2)
                if row1[0].button("▦  我的課表", width="stretch"):
                    close_map_menu()
                    st.switch_page("pages/1_Schedule.py")
                if row1[1].button("↗  通勤資訊", width="stretch"):
                    close_map_menu()
                    st.switch_page("pages/3_Commute.py")
                row2 = st.columns(2)
                if row2[0].button("＄  活動分帳", width="stretch"):
                    close_map_menu()
                    st.switch_page("pages/2_Expense.py")
                if row2[1].button("♙  好友設定", width="stretch"):
                    st.session_state["map_menu_view"] = "friends"
                    st.rerun()
            target_mode = "隱身" if st.session_state.get("share_mode") == ONLINE else "在線"
            st.button(f"切換為{target_mode}", width="stretch", on_click=toggle_share_mode)
            with st.container(key="menu_close"):
                st.button("返回地圖", width="stretch", on_click=close_map_menu)
else:
    if selected_friend:
        with st.container(key="friend_detail"):
            safe_name = html.escape(str(selected_friend["name"]))
            safe_initial = html.escape(str(selected_friend["name"])[:1] or "友")
            safe_activity = html.escape(str(selected_friend.get("activity") or "沒有設定活動"))
            mins = int(selected_friend.get("mins") or 0)
            st.markdown(
                '<div class="friend-summary">'
                f'<div class="friend-avatar">{safe_initial}</div>'
                '<div class="friend-copy">'
                f'<div class="friend-name">{safe_name}</div>'
                f'<div class="friend-activity">{safe_activity}</div>'
                f'<div class="friend-updated">{mins} 分鐘前更新</div>'
                '</div></div>',
                unsafe_allow_html=True,
            )
    with st.container(key="bottom_nav"):
        nav = st.columns(2)
        nav[0].button("◎  地圖", disabled=True, width="stretch")
        if nav[1].button("▦  功能選單", width="stretch"):
            st.session_state["map_menu_open"] = True
            st.rerun()
