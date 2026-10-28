import streamlit as st
from services.ubike import get_nthu_stations

st.title("🚲 校園 YouBike")

stations = get_nthu_stations()

if not stations:
    st.warning("暫時無法取得 YouBike 資料，請稍後再試。")
else:
    st.dataframe(stations)