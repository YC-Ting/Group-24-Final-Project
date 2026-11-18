import streamlit as st
from streamlit_geolocation import streamlit_geolocation

from services.ubike import get_nthu_stations
from services.campus_bus import (
    load_campus_bus, load_nanda, nearest_stop, now_tw, is_expired,
    campus_arrivals, campus_status, has_departures,
    nanda_departures, nanda_status,
)
from services.city_bus import load_config as load_city_bus_config, get_arrivals
from services.ui import bottom_navigation, page_header

LINE_ICONS = {"紅線": "🔴", "綠線": "🟢", "紅線/綠線": "🔴🟢"}
DEST_ICONS = {"往新竹火車站": "🚉", "往高鐵新竹站": "🚄"}
EXPIRED_MSG = "⚠️ 時刻表已過適用期間，班次可能已變更，請至總務處網站確認"


@st.cache_data(ttl=60)
def load_stations():
    return get_nthu_stations()


@st.cache_data
def campus_data():
    return load_campus_bus()


@st.cache_data
def nanda_data():
    return load_nanda()


@st.cache_data
def city_bus_config():
    return load_city_bus_config()


@st.cache_data(ttl=30)
def city_bus_arrivals(_config):
    return get_arrivals(_config)


page_header("MOBILITY", "校園通勤", "單車、校車與市區公車，出門前先看下一班")
bottom_navigation("commute")

tab_bike, tab_bus, tab_nanda, tab_city = st.tabs(
    ["🚲 YouBike", "🚌 校園公車", "🏫 南大區間車", "🚉 對外公車"]
)

# ---------- YouBike ----------
with tab_bike:
    if st.button("🔄 重新整理", key="refresh_bike"):
        load_stations.clear()
        st.rerun()

    stations = load_stations()
    if not stations:
        st.warning("暫時無法取得 YouBike 資料，請稍後再試。")
    else:
        for start in range(0, len(stations), 2):
            cols = st.columns(2)
            for col, s in zip(cols, stations[start:start + 2]):
                detail = f"{s['can_return']} 格可還"
                if s.get("electric"):
                    detail += f" · ⚡{s['electric']} 輛電輔車"
                col.metric(s["name"], f"{s['can_rent']} 輛可借", detail)
        st.caption(f"資料更新時間：{stations[0]['updated_at']}")
        st.caption("資料來源：交通部 TDX 運輸資料流通服務平臺")

# ---------- 校園公車 ----------
with tab_bus:
    data = campus_data()
    if data is None:
        st.error("讀不到 data/campus_bus.json")
    else:
        now = now_tw()
        st.caption(f"時刻表適用期間：{data['valid_from']} ~ {data['valid_to']}")

        if is_expired(now, data):
            st.error(EXPIRED_MSG)

        msg = campus_status(now, data)
        if msg:
            st.info(msg)

        stop_names = list(data["stops"].keys())

        c1, c2 = st.columns([1, 1])
        with c1:
            st.caption("定位到最近的站")
            loc = streamlit_geolocation()
        with c2:
            st.caption("或手動重設")
            if st.button("🔄 重新整理", key="refresh_bus"):
                st.session_state.pop("bus_stop", None)
                st.rerun()

        # 定位結果只當作選單的預設值，使用者隨時可以自己換。
        if loc and loc.get("latitude") and loc.get("longitude"):
            found = nearest_stop(loc["latitude"], loc["longitude"], data)
            if found:
                st.success(f"離你最近：**{found[0]}**（約 {found[1]:.0f} 公尺）")
                st.session_state.setdefault("bus_stop", found[0])
            else:
                st.info("你目前不在校園附近，請自行選擇站牌")

        default_index = stop_names.index(
            st.session_state.get("bus_stop", stop_names[0])
        )
        selected = st.selectbox("站牌", stop_names,
                                index=default_index, key="bus_stop")

        buses = campus_arrivals(selected, now, data, limit=3)
        if not buses:
            if has_departures(selected, now, data):
                st.warning("今天已經沒有班次了。")
            else:
                st.info("這一站沒有發車班次，請到北校門口、綜二館或台積館搭乘。")
        else:
            for b in buses:
                label = f"{LINE_ICONS.get(b['line'], '🚌')} {b['route']}"
                st.metric(label, b["time"].strftime("%H:%M"), b["wait_text"])

# ---------- 南大區間車 ----------
with tab_nanda:
    nd = nanda_data()
    if nd is None:
        st.error("讀不到 data/nanda_shuttle.json")
    else:
        now = now_tw()
        st.caption(f"時刻表適用期間：{nd['valid_from']} ~ {nd['valid_to']}")

        if is_expired(now, nd):
            st.error(EXPIRED_MSG)

        msg = nanda_status(now, nd)
        if msg:
            st.info(msg)

        if st.button("🔄 重新整理", key="refresh_nanda"):
            st.rerun()

        direction = st.radio("方向", list(nd["directions"].keys()),
                             horizontal=True)
        info = nd["directions"][direction]
        st.caption(f"{info['from']} → {info['to']}")

        buses = nanda_departures(direction, now, nd, limit=3)
        if not buses:
            st.warning("今天這個方向已經沒有班次了。")
        else:
            for b in buses:
                tag = " · 付費市區公車 83 號" if b["paid"] else ""
                with st.container(border=True):
                    st.markdown(f"### {b['time'].strftime('%H:%M')}　{b['route']}")
                    st.caption(f"{b['wait_text']}{tag} · {info['routes'][b['route']]}")

        st.caption(f"ℹ️ {nd['note']}")

# ---------- 對外公車 ----------
with tab_city:
    cfg = city_bus_config()
    if cfg is None:
        st.error("讀不到 data/city_bus.json")
    else:
        if st.button("🔄 重新整理", key="refresh_city"):
            city_bus_arrivals.clear()
            st.rerun()

        st.caption(f"從「{cfg['stop_name']}」站（光復路上）出發")

        arrivals = city_bus_arrivals(cfg)
        if not arrivals:
            st.warning("暫時無法取得公車動態，請稍後再試。")
        else:
            for dest, buses in arrivals.items():
                st.subheader(f"{DEST_ICONS.get(dest, '🚌')} {dest}")
                if not buses:
                    st.caption("目前沒有班次資訊")
                    continue

                # 有即時時間的放前面，沒有的收進摺疊區——
                # 「今日未營運」對使用者沒有行動價值，但完全不顯示
                # 又會讓人懷疑是不是漏了班次。
                coming = [b for b in buses if b["minutes"] is not None]
                others = [b for b in buses if b["minutes"] is None]

                if coming:
                    for b in coming:
                        tag = " · 末班車" if b["is_last"] else ""
                        with st.container(border=True):
                            st.markdown(f"**{b['route']}**　{b['text']}{tag}")
                else:
                    st.caption("目前沒有行駛中的班次")

                if others:
                    with st.expander(f"其他 {len(others)} 條路線"):
                        for b in others:
                            st.write(f"{b['route']}　{b['text']}")

            st.caption("資料來源：交通部 TDX 運輸資料流通服務平臺")
