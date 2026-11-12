import random
import string
import requests

import pydeck as pdk
import streamlit as st

from datetime import datetime, timezone, timedelta

from streamlit_autorefresh import st_autorefresh
from streamlit_geolocation import streamlit_geolocation
from supabase import create_client

st.set_page_config(page_title="好友地圖", page_icon="🗺️", layout="wide")
st.title("🗺️ 好友地圖")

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

ACTIVITIES = [
    "📚 讀書",
    "💼 工作",
    "🍜 吃飯",
    "☕ 喝咖啡",
    "🏃 運動",
    "🚌 通勤",
    "🎮 玩樂",
    "😴 休息",
    "✏️ 自訂",
]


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

#登出
with st.sidebar:
    st.header(f"👤 {me['name']}")
    st.button("登出", on_click=st.logout)
    ...

# ---------- 我的位置與狀態 ----------
with st.expander("📍 我的位置與狀態", expanded=True):
    g1, g2 = st.columns([1, 3])
    with g1:
        st.caption("按下取得 GPS")
        loc = streamlit_geolocation()
    gps_ok = bool(loc and loc.get("latitude") and loc.get("longitude"))
    with g2:
        if gps_ok:
            st.success(f"已取得 GPS：{loc['latitude']:.5f}, {loc['longitude']:.5f}")
        else:
            st.info("尚未取得 GPS，可先用下方手動座標（預設新竹）")

    c1, c2, c3 = st.columns(3)
    lat = c1.number_input("緯度", value=float(loc["latitude"]) if gps_ok else 24.8138, format="%.5f")
    lon = c2.number_input("經度", value=float(loc["longitude"]) if gps_ok else 120.9647, format="%.5f")
    radius = c3.slider("建築範圍(公尺)", 200, 1000, 500, 100)

    a1, a2 = st.columns([2, 2])
    act_key = a1.selectbox("目前在做什麼", ACTIVITIES)
    custom = a2.text_input("自訂內容", disabled=(act_key != "✏️ 自訂"), max_chars=20)
    activity = "✏️ " + custom.strip() if act_key == "✏️ 自訂" else act_key
    # emoji = "✏️" if act_key == "✏️ 自訂" else act_key.split()[0]

    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("📤 更新狀態", type="primary"):
        if not activity:
            st.warning("請輸入活動內容")
        else:
            db.table("presence").upsert({
                "user_id": my_id,
                "lat": lat,
                "lon": lon,
                "activity": activity,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).execute()
            st.success("已更新，好友會在 10 秒內看到")
    if b2.button("🚫 停止分享"):
        db.table("presence").delete().eq("user_id", my_id).execute()
        st.info("已停止分享位置")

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
    if data is None:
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
    st.warning(f"建築資料載入失敗（其他原因）：{e}")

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


def centroid(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return sum(xs) / len(xs), sum(ys) / len(ys)


occupants = {}  # 建築索引 -> 人
free_people = []  # 不在任何建築內的人
for person in people:
    found = None
    for idx, b in enumerate(base_buildings):
        if point_in_poly(person["lon"], person["lat"], b["polygon"]):
            found = idx
            break
    if found is None:
        free_people.append(person)
    else:
        occupants.setdefault(found, []).append(person)

buildings = []
labels = []
for idx, b in enumerate(base_buildings):
    occ = occupants.get(idx)
    color = [255, 159, 28, 235] if occ else [170, 175, 190, 200]
    buildings.append({"polygon": b["polygon"], "h": b["h"], "color": color,
                      "occupants": "、".join(o["name"] for o in occ) if occ else "（無人）"})
    if occ:
        cx, cy = centroid(b["polygon"])
        for k, o in enumerate(occ):
            labels.append({
                "position": [cx, cy, b["h"] + 8 + k * 12],
                "label": f"{o['name']}：{o['activity']}",
            })

for o in free_people:
    labels.append({"position": [o["lon"], o["lat"], 6], "label": f"{o['name']}：{o['activity']}"})

dots = [{"position": [o["lon"], o["lat"]],
         "color": [30, 120, 255, 255] if o["is_me"] else [255, 77, 109, 255]}
        for o in people]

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
    ),
    pdk.Layer(
        "TextLayer",
        data=labels,
        get_position="position",
        get_text="label",
        get_size=18,
        get_color=[20, 20, 20, 255],
        get_background_color=[255, 255, 255, 230],
        background=True,
        background_padding=[6, 3],
        character_set="auto",
        font_family="'Microsoft JhengHei', 'Noto Sans TC', sans-serif",
        get_alignment_baseline="'bottom'",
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
