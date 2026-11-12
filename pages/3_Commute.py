import streamlit as st

from services.ubike import get_nthu_stations


@st.cache_data(ttl=60)
def load_stations():
    return get_nthu_stations()


st.title("🚲 校園 YouBike")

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