from datetime import datetime

import streamlit as st
from streamlit_geolocation import streamlit_geolocation

from services.ubike import get_nthu_stations
from services.campus_bus import (
    load_campus_bus, load_nanda, nearest_stop,
    campus_arrivals, campus_status, nanda_departures, nanda_status,
)
from services.campus_bus import (
    load_campus_bus, load_nanda, nearest_stop,
    campus_arrivals, campus_status, has_departures,
    nanda_departures, nanda_status,
)

@st.cache_data(ttl=60)
def load_stations():
    return get_nthu_stations()


@st.cache_data
def campus_data():
    return load_campus_bus()


@st.cache_data
def nanda_data():
    return load_nanda()


st.title("🚌 校園通勤")

tab_bike, tab_bus, tab_nanda = st.tabs(["🚲 YouBike", "🚌 校園公車", "🏫 南大區間車"])

# ---------- YouBike ----------
with tab_bike:
    if st.button("🔄 重新整理"):
        load_stations.clear()
        st.rerun()

    stations = load_stations()
    if not stations:
        st.warning("暫時無法取得 YouBike 資料，請稍後再試。")
    else:
        cols = st.columns(len(stations))
        for col, s in zip(cols, stations):
            col.metric(s["name"], f"{s['can_rent']} 可借", f"{s['can_return']} 可還")
        st.caption(f"資料更新時間：{stations[0]['updated_at']}")

# ---------- 校園公車 ----------
with tab_bus:
    data = campus_data()
    if data is None:
        st.error("讀不到 data/campus_bus.json")
    else:
        now = datetime.now()
        st.caption(f"時刻表適用期間：{data['valid_from']} ~ {data['valid_to']}")

        msg = campus_status(now, data)
        if msg:
            st.info(msg)

        loc = streamlit_geolocation()
        found = None
        if loc and loc.get("latitude") and loc.get("longitude"):
            found = nearest_stop(loc["latitude"], loc["longitude"], data)

        if found:
            st.success(f"離你最近：**{found[0]}**（約 {found[1]:.0f} 公尺）")
            selected = found[0]
        else:
            st.caption("按上方按鈕定位，或自己選一站")
            selected = st.selectbox("站牌", list(data["stops"].keys()))

        buses = campus_arrivals(selected, now, data, limit=3)
        if not buses:
            st.warning("今天已經沒有班次了。")
        else:
            cols = st.columns(len(buses))
            for col, b in zip(cols, buses):
                col.metric(b["route"], b["time"].strftime("%H:%M"), f"{b['wait']} 分鐘後")
        buses = campus_arrivals(selected, now, data, limit=3)
        if not buses:
            if has_departures(selected, now, data):
                st.warning("今天已經沒有班次了。")
            else:
                st.info("這一站沒有發車班次，請到北校門口、綜二館或台積館搭乘。")
        else:
            cols = st.columns(len(buses))
            for col, b in zip(cols, buses):
                col.metric(b["route"], b["time"].strftime("%H:%M"), f"{b['wait']} 分鐘後")
# ---------- 南大區間車 ----------
with tab_nanda:
    nd = nanda_data()
    if nd is None:
        st.error("讀不到 data/nanda_shuttle.json")
    else:
        now = datetime.now()
        st.caption(f"時刻表適用期間：{nd['valid_from']} ~ {nd['valid_to']}")

        msg = nanda_status(now, nd)
        if msg:
            st.info(msg)

        direction = st.radio("方向", list(nd["directions"].keys()), horizontal=True)
        info = nd["directions"][direction]
        st.caption(f"{info['from']} → {info['to']}")

        buses = nanda_departures(direction, now, nd, limit=3)
        if not buses:
            st.warning("今天這個方向已經沒有班次了。")
        else:
            for b in buses:
                tag = "　💰 付費市區公車 83 號" if b["paid"] else ""
                st.write(
                    f"**{b['time'].strftime('%H:%M')}**（{b['wait']} 分鐘後）"
                    f"　{b['route']}{tag}"
                )
                st.caption(info["routes"][b["route"]])

        st.caption(f"ℹ️ {nd['note']}")