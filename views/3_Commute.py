import streamlit as st

from services.i18n import option_labeler, translate, wait_label
from streamlit_geolocation import streamlit_geolocation
from streamlit_autorefresh import st_autorefresh

from services.ubike import campus_bike_stations
from services.campus_bus import *
from services.city_bus import load_config as load_city_bus_config, get_arrivals
from services.ui import page_header

LINE_ICONS = {"紅線": "🔴", "綠線": "🟢", "紅線/綠線": "🔴🟢"}
DEST_ICONS = {"往新竹火車站": "🚉", "往高鐵新竹站": "🚄"}
EXPIRED_MSG = translate("⚠️ 時刻表已過適用期間，班次可能已變更，請至總務處網站確認")

st_autorefresh(60000) # 60s auto refresh

@st.cache_data
def campus_data():
    return load_campus_bus()


@st.cache_data
def nanda_data():
    return load_nanda()


@st.cache_data
def city_bus_config():
    return load_city_bus_config()


@st.cache_data(ttl=60)
def city_bus_arrivals(_config):
    return get_arrivals(_config)


def arrival_label(bus):
    return translate(bus["text"]) if bus["minutes"] is None else wait_label(bus["minutes"], "即將進站")


page_header("MOBILITY", "校園通勤", "單車、校車與市區公車，出門前先看下一班")

tab_bike, tab_bus, tab_nanda, tab_city = st.tabs(
    ["🚲 YouBike", translate("🚌 校園公車"), translate("🏫 南大區間車"), translate("🚉 對外公車")]
)

# ---------- YouBike ----------
with tab_bike:
    if st.button(translate("🔄 重新整理"), key="refresh_bike"):
        pass # ttl is 60 is just enough for a update, no need to request again. and press button will auto rerun

    stations = campus_bike_stations(wait_seconds=3)
    for start in range(0, len(stations), 2):
        cols = st.columns(2)
        for col, station in zip(cols, stations[start:start + 2]):
            if station["can_rent"] is None:
                col.metric(translate(station["name"]), translate("尚無即時資料"))
                continue
            detail = translate("{0} 格可還", station['can_return'])
            if station.get("electric"):
                detail += translate(" · ⚡{0} 輛電輔車", station['electric'])
            col.metric(translate(station["name"]), translate("{0} 輛可借", station['can_rent']), detail)
            col.caption(f"{station['updated_at']} · {station['source']}")

# ---------- 校園公車 ----------
with tab_bus:
    data = campus_data()
    if data is None:
        st.error(translate("讀不到 data/campus_bus.json"))
        st.stop()

    now = now_tw()
    st.caption(translate("時刻表適用期間：{0} ~ {1}", data['valid_from'], data['valid_to']))

    if is_expired(now, data):
        st.error(EXPIRED_MSG)

    msg = campus_status(now, data)
    if msg:
        st.info(translate(msg))

    stop_names = list(data["stops"].keys())

    c1, c2 = st.columns([1, 1])
    with c1:
        st.caption(translate("定位到最近的站"))
        loc = streamlit_geolocation()
    with c2:
        st.caption(translate("或手動重設"))
        if st.button(translate("🔄 重新整理"), key="refresh_bus"):
            st.session_state.pop("bus_stop", None)
            st.rerun()

    # 定位結果只當作選單的預設值，使用者隨時可以自己換。
    if loc and loc.get("latitude") and loc.get("longitude"):
        found = nearest_stop(loc["latitude"], loc["longitude"], data)
        if found:
            st.success(translate("離你最近：**{0}**（約 {1:.0f} 公尺）", translate(found[0]), found[1]))
            st.session_state.setdefault("bus_stop", found[0])
    stop = st.selectbox(translate("查看發車站"), stop_names, key="bus_stop", format_func=option_labeler())
    buses = campus_arrivals(stop, now, data)
    if not buses:
        st.caption(translate("這一站目前沒有公告的後續發車班次。"))
    for b in buses:
        label = f"{LINE_ICONS.get(b['line'], '🚌')} {translate(b['line'] or b['route'])}"
        st.metric(label, b["time"].strftime("%H:%M"), wait_label(b["wait"]))

# ---------- 南大區間車 ----------
with tab_nanda:
    nd = nanda_data()
    if nd is None:
        st.error(translate("讀不到 data/nanda_shuttle.json"))
    else:
        now = now_tw()
        st.caption(translate("時刻表適用期間：{0} ~ {1}", nd['valid_from'], nd['valid_to']))

        if is_expired(now, nd):
            st.error(EXPIRED_MSG)

        msg = nanda_status(now, nd)
        if msg:
            st.info(translate(msg))

        if st.button(translate("🔄 重新整理"), key="refresh_nanda"):
            st.rerun()

        direction = st.radio(translate("方向"), list(nd["directions"]), horizontal=True, format_func=option_labeler(), key="nanda_direction")
        info = nd["directions"][direction]
        st.caption(f"{translate(info['from'])} → {translate(info['to'])}")

        buses = nanda_departures(direction, now, nd, limit=3)
        if not buses:
            st.warning(translate("今天這個方向已經沒有班次了。"))
        else:
            for b in buses:
                tag = translate(" · 付費市區公車 83 號") if b["paid"] else ""
                with st.container(border=True):
                    st.markdown(f"### {b['time'].strftime('%H:%M')} · {translate(b['route'])}")
                    stops = " → ".join(translate(stop) for stop in info["routes"][b["route"]].split("→"))
                    st.caption(f"{wait_label(b['wait'])}{tag} · {stops}")

        st.caption(f"ℹ️ {translate(nd['note'])}")

# ---------- 對外公車 ----------
with tab_city:
    cfg = city_bus_config()
    if cfg is None:
        st.error(translate("讀不到 data/city_bus.json"))
    else:
        if st.button(translate("🔄 重新整理"), key="refresh_city"):
            pass # same as ubike

        st.caption(translate("從「{0}」站（光復路上）出發", translate(cfg["stop_name"])))

        arrivals = city_bus_arrivals(cfg)
        if not arrivals:
            st.warning(translate("暫時無法取得公車動態，請稍後再試。"))
        else:
            for dest, buses in arrivals.items():
                st.subheader(f"{DEST_ICONS.get(dest, '🚌')} {translate(dest)}")
                if not buses:
                    st.caption(translate("目前沒有班次資訊"))
                    continue

                # 有即時時間的放前面，沒有的收進摺疊區——
                # 「今日未營運」對使用者沒有行動價值，但完全不顯示
                # 又會讓人懷疑是不是漏了班次。
                coming = [b for b in buses if b["minutes"] is not None]
                others = [b for b in buses if b["minutes"] is None]

                if coming:
                    for b in coming:
                        tag = translate(" · 末班車") if b["is_last"] else ""
                        with st.container(border=True):
                            st.markdown(f"**{b['route']}** · {arrival_label(b)}{tag}")
                else:
                    st.caption(translate("目前沒有行駛中的班次"))

                if others:
                    with st.expander(translate("其他 {0} 條路線", len(others))):
                        for b in others:
                            st.write(f"{b['route']} · {arrival_label(b)}")

            st.caption(translate("資料來源：交通部 TDX 運輸資料流通服務平臺"))
