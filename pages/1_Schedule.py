import pandas as pd
import streamlit as st

from services import schedule as sch
from services.update_course import update


st.title("📅 課表")

@st.cache_data
def get_courses():
    return sch.load_courses()

if(update()):
    st.cache_data.clear()

try:
    courses = get_courses()
except FileNotFoundError:
    st.error(f"找不到課程資料：{sch.COURSE_FILE}")
    st.stop()

if "my_courses" not in st.session_state:
    st.session_state.my_courses = sch.load_saved(courses)


def add_course(code):
    st.session_state.my_courses.append(code)
    sch.save_schedule(st.session_state.my_courses)


def remove_course(code):
    st.session_state.my_courses.remove(code)
    sch.save_schedule(st.session_state.my_courses)


tab_search, tab_table = st.tabs(["🔍 搜尋課程", "📅 我的課表"])

with tab_search:
    keyword = st.text_input("輸入課名（中文或英文）")
    results = sch.search_courses(courses, keyword)

    if keyword:
        st.write(f"找到 {len(results)} 筆" + ("（只顯示前 30 筆）" if len(results) > 30 else ""))

    for c in results[:30]:
        code = c["科號"]
        with st.container(border=True):
            st.markdown(f"**{c['課名']}**　{c['英文名']}")
            time_text = (
                " ".join(f"週{d}第{', '.join(p)}節" for d, p in c["時段"].items())
                if c["時段"] else "無固定上課時間"
            )
            st.caption(
                f"{code}｜{c['老師']}｜{c['學分']} 學分｜{c['教室'] or '無教室'}｜{time_text}"
            )

            if code in st.session_state.my_courses:
                st.button("已加入", key=f"added_{code}", disabled=True)
            else:
                conflicts = sch.find_conflicts(code, st.session_state.my_courses, courses)
                if conflicts:
                    st.warning("與以下課程衝堂：" + "、".join(conflicts))
                st.button(
                    "仍要加入" if conflicts else "加入課表",
                    key=f"add_{code}",
                    on_click=add_course,
                    args=(code,),
                )

with tab_table:
    mine = st.session_state.my_courses
    if not mine:
        st.info("還沒有加入任何課程，先去搜尋吧。")
    else:
        st.write(f"已選 {len(mine)} 門課，共 {sch.total_credits(mine, courses):g} 學分")

        days, periods, cell = sch.build_grid_data(mine, courses)
        df = pd.DataFrame(
            [["\n".join(cell.get((d, p), [])) for d in days] for p in periods],
            index=[f"第{p}節" for p in periods],
            columns=[f"週{d}" for d in days],
        )
        st.dataframe(df, use_container_width=True)

        st.subheader("已選課程")
        for code in mine:
            c = courses[code]
            col1, col2 = st.columns([5, 1])
            col1.write(f"{c['課名']}｜{c['老師']}｜{c['教室'] or '無教室'}")
            col2.button("移除", key=f"rm_{code}", on_click=remove_course, args=(code,))
