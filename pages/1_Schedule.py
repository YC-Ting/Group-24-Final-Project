import json
import uuid
import streamlit as st

from pathlib import Path

from services import update_course, build_html
from services import schedule as sch

PERIOD_TIMES = {
    "1": "08:00-08:50",
    "2": "09:00-09:50",
    "3": "10:10-11:00",
    "4": "11:10-12:00",
    "n": "12:10-13:00",
    "5": "13:20-14:10",
    "6": "14:20-15:10",
    "7": "15:30-16:20",
    "8": "16:30-17:20",
    "9": "17:30-18:20",
    "a": "18:30-19:20",
    "b": "19:30-20:20",
    "c": "20:30-21:20",
    "d": "21:30-22:20",
}


# 自訂課程存放位置
CUSTOM_FILE = Path(__file__).parent.parent / "data" / "custom_courses.json"
CUSTOM_PREFIX = "custom-"
DAY_ORDER = ["一", "二", "三", "四", "五", "六", "日", "M", "T", "W", "R", "F", "S", "U"]


def load_custom():
    try:
        return json.loads(CUSTOM_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_custom(custom):
    CUSTOM_FILE.write_text(
        json.dumps(custom, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def add_custom_course(name         : str, 
                      cust_room    : str, 
                      cust_teacher : str, 
                      cust_credit  : float, 
                      cust_days    : list, 
                      cust_period  : dict):
    ss = st.session_state
    if not name:
        ss["custom_msg"] = ("error", "請輸入課名")
        return

    slots = {}
    for d in cust_days:
        ps = cust_period[f"cust_p_{d}"]
        if ps:
            slots[d] = ps

    code = f"{CUSTOM_PREFIX}{uuid.uuid4().hex[:6]}"
    course = {
        "course_id": code,
        "course_name": name,
        # "course_english_name": "", #uncomment when needed
        "course_teacher_name": cust_teacher.strip(),
        "course_credits": cust_credit,
        "course_classroom": cust_room.strip(),
        "course_time": slots,
    }
    custom = load_custom()
    custom[code] = course
    save_custom(custom)
    total_courses[code] = course

    conflicts = sch.find_conflicts(code, ss["my_courses"], total_courses)
    ss["my_courses"].append(code)
    sch.save_schedule(ss["my_courses"])

    if conflicts:
        ss["custom_msg"] = ("warning", f"已加入「{name}」，但與以下課程衝堂：" + "、".join(conflicts))
    else:
        ss["custom_msg"] = ("success", f"已加入「{name}」")


def add_course(code):
    st.session_state["my_courses"].append(code)
    sch.save_schedule(st.session_state["my_courses"])


def remove_course(code):
    st.session_state["my_courses"].remove(code)
    sch.save_schedule(st.session_state["my_courses"])
    if code.startswith(CUSTOM_PREFIX):
        custom = load_custom()
        custom.pop(code, None)
        save_custom(custom)


def day_sort_key(d):
    return DAY_ORDER.index(d) if d in DAY_ORDER else len(DAY_ORDER)


@st.cache_data
def get_courses():
    return sch.load_courses()


def next_page():
    current_page = st.session_state["pages"]
    max_page = st.session_state["total_course"]
    if (current_page + 1) * 30 < max_page:
        st.session_state["pages"] += 1


def last_page():
    current_page = st.session_state["pages"]
    if current_page > 0:
        st.session_state["pages"] -= 1


if(update_course.update()):
    st.write("第一次使用，更新資料可能比較久...")
    st.cache_data.clear()

try:
    base_courses = get_courses()
except FileNotFoundError:
    st.error(f"找不到課程資料：{sch.COURSE_FILE}")
    st.stop()

total_courses = {**base_courses, **load_custom()}

DAY_OPTIONS = sorted(
    {d for c in base_courses.values() for d in c["course_time"].keys()}, key = day_sort_key
) or DAY_ORDER[:7]


if "my_courses" not in st.session_state:
    st.session_state["my_courses"] = sch.load_saved(total_courses)
if "input" not in st.session_state:
    st.session_state["input"] = None


@st.cache_data
def search(keyword):
    return sch.search_courses(base_courses, keyword)


st.title("課表")

tab_search, tab_custom, tab_table = st.tabs(["搜尋課程", "自訂課程", "我的課表"])

with tab_search:
    keyword = st.text_input("輸入課名（中文或英文）")
    results = search(keyword)

    found_course_len = len(results)
    st.write(f"找到 {found_course_len} 筆")
    if keyword and keyword != st.session_state["input"]:
        st.session_state["input"] = keyword
        st.session_state["found_course_len"] = found_course_len
        st.session_state["pages"] = 0
    
    if results:
        current_page = st.session_state["pages"]
        max_page = st.session_state["found_course_len"]
        if (current_page + 1) * 30 < max_page:
            last_data = (current_page + 1) * 30
        else:
            last_data = max_page

        st.write(f"顯示 {current_page * 30 + 1} 到 {last_data} 筆資料")

        for c in results[current_page * 30 : last_data]:
            code = c["course_id"]
            with st.container(border=True):
                st.markdown(f"**{c['course_name']}**　{c['course_english_name']}")
                time_text = (
                    "、".join(f"週{d}第{', '.join(p)}節" for d, p in c["course_time"].items())
                    if c["course_time"] else "無固定上課時間"
                )
                st.caption(
                    f"{code}｜{c['course_teacher_name']}｜{c['course_credits']} 學分｜{c['course_classroom'] or '無教室'}｜{time_text}"
                )

                if code in st.session_state["my_courses"]:
                    st.button("已加入", key=f"added_{code}", disabled=True)
                else:
                    conflicts = sch.find_conflicts(code, st.session_state["my_courses"], total_courses)
                    if conflicts:
                        st.warning("與以下課程衝堂：" + "、".join(conflicts))
                    st.button(
                        "仍要加入" if conflicts else "加入課表",
                        key=f"add_{code}",
                        on_click=add_course,
                        args=(code,),
                    )
        st.button("下一頁", on_click = next_page, disabled = last_data == max_page)
        st.button("上一頁", on_click = last_page, disabled = current_page <= 0)

with tab_table:
    my_courses = st.session_state["my_courses"]
    if not my_courses:
        st.info("還沒有加入任何課程，先去搜尋吧。")
    else:
        st.write(f"已選 {len(my_courses)} 門課，共 {sch.total_credits(my_courses, total_courses):g} 學分")

        days, periods = sch.build_grid_data(my_courses, total_courses)
        days.sort(key = day_sort_key)
        st.markdown(build_html.build_table_html(days, periods, my_courses, total_courses), unsafe_allow_html=True)

        st.subheader("已選課程")
        for code in my_courses:
            c = total_courses[code]
            col1, col2 = st.columns([5, 1])
            tag = "（自訂）" if code.startswith(CUSTOM_PREFIX) else ""
            col1.write(f"{c['course_name']}{tag}｜{c['course_teacher_name'] or '無老師'}｜{c['course_classroom'] or '無教室'}")
            col2.button("移除", key=f"rm_{code}", on_click=remove_course, args=(code,))

with tab_custom:
    st.caption("自行新增不在課程資料裡的課程（例如社團、打工、補習），會直接加入我的課表。")
    cust_name = st.text_input("課名")
    col_a, col_b, col_c = st.columns(3)
    cust_teacher = col_a.text_input("老師（選填）")
    cust_room = col_b.text_input("教室（選填）")
    cust_credit = col_c.number_input("學分", min_value=0.0, step=0.5, value=2.0)

    cust_days = st.multiselect(
        "上課星期（選填）",
        DAY_OPTIONS,
        format_func=lambda d: f"週{d}",
    )
    cust_days.sort(key=day_sort_key)

    cust_period = dict()
    for d in cust_days:
        temp = st.multiselect(
            f"週{d}的節次",
            list(PERIOD_TIMES),
            format_func=lambda p: f"第{p}節 ({PERIOD_TIMES[p]})",
        )
        cust_period[f"cust_p_{d}"] = temp

    st.button("加入自訂課程", on_click=add_custom_course, args=(cust_name, cust_room, cust_teacher, cust_credit, cust_days, cust_period))

    msg = st.session_state.pop("custom_msg", None)
    if msg:
        getattr(st, msg[0])(msg[1])
