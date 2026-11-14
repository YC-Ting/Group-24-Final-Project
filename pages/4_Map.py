import base64
import io
import os
import random
import string
import time
from datetime import datetime, timezone, timedelta

import pydeck as pdk
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from streamlit_autorefresh import st_autorefresh
from streamlit_geolocation import streamlit_geolocation
from streamlit_js_eval import get_geolocation
from supabase import create_client

st.set_page_config(page_title="好友地圖", page_icon="🗺️", layout="wide")
st.title("好友地圖")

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

# 每 60 秒自動刷新，取得好友最新狀態， ..我覺得10秒有點快，可能1~5分鐘一次就好吧(2min now)
st_autorefresh(interval=60000, key="auto_refresh")

ACTIVITIES = {
    "📚 讀書": "讀書",
    "💼 工作": "工作",
    "🍜 吃飯": "吃飯",
    "☕ 喝咖啡": "喝咖啡",
    "🏃 運動": "運動",
    "🚌 通勤": "通勤",
    "🎮 玩樂": "玩樂",
    "😴 休息": "休息",
}


# ---------- 標籤圖片（用 PIL 畫，字體清晰） ----------
BOLD_FONTS = [
    "C:/Windows/Fonts/msjhbd.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]
REGULAR_FONTS = [
    "C:/Windows/Fonts/msjh.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
EMOJI_FONTS = [
    "C:/Windows/Fonts/seguiemj.ttf",
    "/System/Library/Fonts/Apple Color Emoji.ttc",
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
]
USE_EMOJI = True  # 如果表情符號顯示成方框，改成 False


def find_font(paths, size):
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


@st.cache_data(show_spinner=False)
def make_label(name, emoji, act, is_me):
    S = 2  # 以 2 倍解析度繪製，畫面才不會糊
    f_name = find_font(BOLD_FONTS, 17 * S)
    f_act = find_font(REGULAR_FONTS, 14 * S)
    f_emo = find_font(EMOJI_FONTS, 14 * S) if (USE_EMOJI and emoji) else None
    border = (30, 120, 255, 255) if is_me else (255, 77, 109, 255)

    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w_name = tmp.textlength(name, font=f_name)
    w_act = tmp.textlength(act, font=f_act)
    w_emo = (tmp.textlength(emoji, font=f_emo) + 8) if f_emo else 0
    line1_h, line2_h = 17 * S + 6, 14 * S + 6

    padx, pady, margin, tail = 16 * S, 8 * S, 4, 9 * S
    card_w = int(max(w_name, w_act + w_emo) + padx * 2)
    card_h = int(pady * 2 + line1_h + line2_h)
    W, H = card_w + margin * 2, card_h + tail + margin * 2

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (margin, margin, margin + card_w, margin + card_h),
        radius=12 * S, fill=(255, 255, 255, 235), outline=border, width=3,
    )
    cx, by = W // 2, margin + card_h
    d.polygon([(cx - 8 * S, by - 1), (cx + 8 * S, by - 1), (cx, by + tail)], fill=border)

    d.text(((W - w_name) / 2, margin + pady), name, font=f_name, fill=(25, 25, 35, 255))

    x2 = (W - (w_act + w_emo)) / 2
    y2 = margin + pady + line1_h
    if f_emo:
        try:
            d.text((x2, y2), emoji, font=f_emo, embedded_color=True)
        except Exception:
            pass
    d.text((x2 + w_emo, y2), act, font=f_act, fill=(90, 95, 110, 255))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return uri, W, H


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
    st.subheader("歡迎！請先登入")
    st.button("用 Google 登入", type="primary", on_click=st.login)
    st.stop()

# 2) 已登入 → 用 email 找到自己的資料
email = st.user.email
me = get_profile(email)

# 3) 第一次登入 → 取暱稱建立資料
if me is None:
    st.subheader("第一次來？取一個暱稱吧")
    nick = st.text_input("暱稱", value=st.user.get("name", "") or "", max_chars=12)
    if st.button("建立帳號", type="primary") and nick.strip():
        create_profile(nick.strip(), email)
        st.rerun()
    st.stop()

my_id = me["id"]

# ---------- 側邊欄：好友 ----------
with st.sidebar:
    st.header(f"👤 {me['name']}")
    st.write("你的好友代碼：")
    st.code(me["friend_code"])

    st.subheader("➕ 加好友")
    code_in = st.text_input("輸入對方的好友代碼").strip().upper()
    if st.button("加入好友") and code_in:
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

    st.divider()
    st.button("登出", on_click=st.logout)

# ---------- 我的位置與狀態 ----------
REFRESH_SEC = 60  # 自動更新間隔（秒）


def publish_presence(lat, lon, activity_text):
    db.table("presence").upsert({
        "user_id": my_id,
        "lat": lat,
        "lon": lon,
        "activity": activity_text,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).execute()
    st.session_state["last_publish"] = time.time()


def stop_sharing():
    st.session_state["auto_share"] = False
    st.session_state.pop("last_publish", None)
    db.table("presence").delete().eq("user_id", my_id).execute()


with st.expander("📍 我的位置與狀態", expanded=True):
    auto_share = st.toggle("📡 自動分享位置（每分鐘更新）", key="auto_share")

    if auto_share:
        # 每分鐘換一次 key，瀏覽器就會重新取得一次 GPS
        bucket = int(time.time() // REFRESH_SEC)
        loc = get_geolocation(component_key=f"geo_{bucket}")
        if loc and "error" in loc:
            if loc["error"].get("code") == 1:
                st.error("定位權限被拒絕，請在瀏覽器設定中允許此網站使用位置")
            else:
                st.warning(f"定位失敗：{loc['error'].get('message', '')}")
        elif loc and "coords" in loc:
            st.session_state["last_gps"] = (
                loc["coords"]["latitude"],
                loc["coords"]["longitude"],
            )
    else:
        g1, g2 = st.columns([1, 3])
        with g1:
            st.caption("按下取得 GPS")
            manual = streamlit_geolocation()
        if manual and manual.get("latitude") and manual.get("longitude"):
            st.session_state["last_gps"] = (manual["latitude"], manual["longitude"])

    gps = st.session_state.get("last_gps")
    if gps:
        st.success(f"已取得 GPS：{gps[0]:.5f}, {gps[1]:.5f}")
    elif auto_share:
        st.info("正在取得 GPS，請在瀏覽器彈出的視窗按「允許」...")
    else:
        st.info("尚未取得 GPS，可先用下方手動座標（預設新竹）")

    c1, c2, c3 = st.columns(3)
    lat = c1.number_input("緯度", value=float(gps[0]) if gps else 24.8138, format="%.5f")
    lon = c2.number_input("經度", value=float(gps[1]) if gps else 120.9647, format="%.5f")
    radius = c3.slider("建築範圍(公尺)", 200, 1000, 500, 100)

    a1, a2 = st.columns([2, 2])
    act_key = a1.selectbox("目前在做什麼", ACTIVITIES)
    custom = a2.text_input("自訂內容", disabled=(act_key != "✏️ 自訂"), max_chars=20)
    activity = custom.strip() if act_key == "✏️ 自訂" else ACTIVITIES[act_key]
    emoji = "✏️" if act_key == "✏️ 自訂" else act_key.split(" ")[0]
    activity_text = f"{emoji} {activity}" if activity else ""

    # 自動模式：到時間就自動寫入資料庫
    if auto_share and gps and activity:
        last = st.session_state.get("last_publish", 0)
        if time.time() - last >= REFRESH_SEC - 5:
            publish_presence(lat, lon, activity_text)
        st.caption("自動分享中，每分鐘更新一次位置")
    elif auto_share and not activity:
        st.warning("請先輸入活動內容，才會開始分享")

    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("📤 立即更新", type="primary"):
        if not activity:
            st.warning("請輸入活動內容")
        else:
            publish_presence(lat, lon, activity_text)
            st.success("已更新，好友會在 10 秒內看到")
    b2.button("🚫 停止分享", on_click=stop_sharing)

# ---------- 建築資料 ----------
OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

HEADERS = {"User-Agent": "MyStreamlitMapApp/1.0 (personal project)", "Accept": "*/*"}


@st.cache_data(ttl=3600, show_spinner="載入建築資料...")
def load_buildings(lat, lon, radius):
    query = f"""
    [out:json][timeout:25];
    way["building"](around:{radius},{lat},{lon});
    out geom;
    """
    data, last_err = None, []
    for url in OVERPASS_SERVERS:
        try:
            r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=40)
            r.raise_for_status()
            data = r.json()
            break
        except requests.HTTPError:
            last_err.append("failed post request")
        except Exception as e:
            last_err.append(f"other error {e}")
    else:
        raise RuntimeError(last_err)

    rows = []
    for w in data.get("elements", []):
        geom = w.get("geometry")
        if not geom or len(geom) < 4:
            continue
        tags = w.get("tags", {})
        try:
            h = float(str(tags.get("height", "")).replace("m", "").strip())
        except ValueError:
            try:
                h = float(tags.get("building:levels", 3)) * 3
            except ValueError:
                h = 10
        h = max(h, 6)
        rows.append({"polygon": [[p["lon"], p["lat"]] for p in geom], "h": h})
    return rows

base_buildings = []
try:
    base_buildings = load_buildings(round(lat, 4), round(lon, 4), radius)
except RuntimeError as e:
    st.warning("所有 Overpass 伺服器請求失敗：\n" + 
               '\n'.join(f"Link {i} fail due to {j}" for i, j in zip(OVERPASS_SERVERS, e.args[0])))
except Exception as e:
    base_buildings = []
    st.warning(f"建築資料載入失敗：{e}")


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
            if now - t > timedelta(hours=2):
                continue  # 超過 2 小時沒更新視為離線
            mins = int((now - t).total_seconds() // 60)
        except Exception:
            mins = 0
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
    color = [255, 159, 28, 255] if occ else [170, 175, 190, 255]  # 不透明
    buildings.append({
        "polygon": b["polygon"],
        "h": b["h"],
        "color": color,
        "occupants": "、".join(o["name"] for o in occ) if occ else "（無人）",
    })
    for o in occ or []:
        person_z[o["id"]] = b["h"]

dots = []
labels = []
stack = {}  # 同一個位置有多人時，標籤往上疊
for o in people:
    z = person_z.get(o["id"], 0) + 2
    key = (round(o["lat"], 5), round(o["lon"], 5))
    k = stack.get(key, 0)
    stack[key] = k + 1

    dots.append({
        "position": [o["lon"], o["lat"], z],
        "color": [30, 120, 255, 255] if o["is_me"] else [255, 77, 109, 255],
    })

    # 活動文字拆成「表情符號」和「文字」
    parts = o["activity"].split(" ", 1)
    emo, act = (parts[0], parts[1]) if len(parts) == 2 else ("", o["activity"])
    uri, W, H = make_label(o["name"], emo, act, o["is_me"])
    labels.append({
        "position": [o["lon"], o["lat"], z],
        "icon_data": {
            "url": uri,
            "width": W,
            "height": H,
            # anchorY 超過圖片高度 = 圖片往上飄；同位置多人時依序往上疊
            "anchorY": H + 24 + k * (H + 12),
        },
        "size": H / 2,  # 螢幕上的顯示高度（像素）；想放大就乘以 1.3、1.5
    })

# ---------- 地圖 ----------
style_options = ["無底圖（只看建築）", "Carto 淺色", "Carto 深色"]
if MAPTILER_KEY:
    style_options.append("MapTiler streets")
style_choice = st.selectbox("底圖", style_options)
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
        data=buildings,
        get_polygon="polygon",
        get_elevation="h",
        extruded=True,
        wireframe=True,
        opacity=1,
        get_fill_color="color",
        get_line_color=[90, 90, 110],
        pickable=True,
    ),
    pdk.Layer(
        "ScatterplotLayer",
        data=dots,
        get_position="position",
        get_fill_color="color",
        get_line_color=[255, 255, 255],
        stroked=True,
        line_width_min_pixels=2,
        radius_min_pixels=7,
        get_radius=4,
        parameters={"depthTest": False},
    ),
    pdk.Layer(
        "IconLayer",
        data=labels,
        get_icon="icon_data",
        get_position="position",
        get_size="size",
        parameters={"depthTest": False},
    ),
]

view_state = pdk.ViewState(latitude=lat, longitude=lon, zoom=17, pitch=60, bearing=-20)

st.pydeck_chart(
    pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_style=map_style,
        tooltip={"text": "在這裡：{occupants}\n高度：{h} 公尺"},
    ),
    width='stretch',
    height=620,
)

# ---------- 好友列表 ----------
st.subheader(f"👥 好友（{friend_count} 人）")
others = [p for p in people if not p["is_me"]]
if not others:
    st.caption("目前沒有好友在線上分享狀態。把你的好友代碼傳給朋友，請他們加你！")
for o in others:
    st.write(f"**{o['name']}**　{o['activity']}　（{o['mins']} 分鐘前更新）")
