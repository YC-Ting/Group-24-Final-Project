import streamlit as st

st.set_page_config(page_title="Campus & Daily Life Assistant", page_icon="🎓", layout="centered")

st.title("🎓 Campus & Daily Life Assistant")
st.caption("校園與日常生活小幫手")

st.divider()

col1, col2, col3 = st.columns(3)

with col1:
    with st.container(border=True):
        st.markdown("### 📅 課表")
        st.write("搜尋課程、加入課表、衝堂提醒")
        st.page_link("pages/1_Schedule.py", label="進入課表", icon="📅", use_container_width=True)

with col2:
    with st.container(border=True):
        st.markdown("### 💰 活動分帳")
        st.write("拍照記錄收據，自動分攤費用")
        st.page_link("pages/2_Expense.py", label="進入分帳", icon="💰", use_container_width=True)

with col3:
    with st.container(border=True):
        st.markdown("### 🚌 通勤")
        st.write("公車、火車時刻與路線查詢")
        st.page_link("pages/3_Commute.py", label="進入通勤", icon="🚌", use_container_width=True)
