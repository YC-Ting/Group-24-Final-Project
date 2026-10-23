import html
import json
import uuid
import streamlit as st

from collections import defaultdict
from pathlib import Path

from services import schedule as sch
from services.update_course import update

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


def day_sort_key(d):
    return (DAY_ORDER.index(d), d) if d in DAY_ORDER else (len(DAY_ORDER), d)


def period_header(p):
    t = PERIOD_TIMES.get(str(p))
    return f"第{p}節<br>{t}" if t else f"第{p}節"


def build_table_html(days, periods, mine, courses):
    # 每格內容：加粗課名 + 換行 + 教室
    grid = defaultdict(list)
    for code in mine:
        c = courses[code]
        name = html.escape(str(c["課名"]))
        room = html.escape(str(c["教室"] or "無教室"))
        for d, ps in c["時段"].items():
            for p in ps:
                grid[(d, p)].append(f"<b>{name}</b><br>{room}")

    head = "<tr><th></th>" + "".join(f"<th>週{d}</th>" for d in days) + "</tr>"
    rows = []
    for p in periods:
        tds = "".join(
            f"<td>{'<hr>'.join(grid.get((d, p), []))}</td>" for d in days
        )
        rows.append(f"<tr><th>{period_header(p)}</th>{tds}</tr>")

    style = (
        "<style>"
        ".sch{border-collapse:collapse;width:100%;font-size:0.9rem;}"
        ".sch th,.sch td{border:1px solid rgba(128,128,128,0.4);"
        "padding:6px 8px;text-align:center;vertical-align:middle;}"
        ".sch th{background:rgba(128,128,128,0.15);white-space:nowrap;}"
        ".sch hr{margin:4px 0;border:0;border-top:1px dashed rgba(128,128,128,0.5);}"
        "</style>"
    )
    return style + f'<table class="sch">{head}{"".join(rows)}</table>'


st.title("課表")

@st.cache_data
def get_courses():
    return sch.load_courses()

if(update()):
    st.cache_data.clear()

try:
    base_courses = get_courses()
except FileNotFoundError:
    st.error(f"找不到課程資料：{sch.COURSE_FILE}")
    st.stop()

courses = {**base_courses, **load_custom()}
DAY_OPTIONS = sorted(
    {d for c in base_courses.values() for d in c["時段"]}, key=day_sort_key
) or DAY_ORDER[:7]

if "my_courses" not in st.session_state:
    st.session_state.my_courses = sch.load_saved(courses)
if "input" not in st.session_state:
    st.session_state["input"] = None

def add_course(code):
    st.session_state.my_courses.append(code)
    sch.save_schedule(st.session_state.my_courses)


def remove_course(code):
    st.session_state.my_courses.remove(code)
    sch.save_schedule(st.session_state.my_courses)
    if code.startswith(CUSTOM_PREFIX):
        custom = load_custom()
        custom.pop(code, None)
        save_custom(custom)


def add_custom_course():
    ss = st.session_state
    name = ss["cust_name"].strip()
    if not name:
        ss["custom_msg"] = ("error", "請輸入課名")
        return

    slots = {}
    for d in sorted(ss["cust_days"], key=day_sort_key):
        ps = [p for p in PERIOD_TIMES if p in ss.get(f"cust_p_{d}", [])]
        if ps:
            slots[d] = ps

    code = f"{CUSTOM_PREFIX}{uuid.uuid4().hex[:6]}"
    course = {
        "科號": code,
        "課名": name,
        "英文名": "",
        "老師": ss["cust_teacher"].strip(),
        "學分": ss["cust_credit"],
        "教室": ss["cust_room"].strip(),
        "時段": slots,
    }
    custom = load_custom()
    custom[code] = course
    save_custom(custom)
    courses[code] = course

    conflicts = sch.find_conflicts(code, ss.my_courses, courses)
    ss.my_courses.append(code)
    sch.save_schedule(ss.my_courses)

    if conflicts:
        ss["custom_msg"] = ("warning", f"已加入「{name}」，但與以下課程衝堂：" + "、".join(conflicts))
    else:
        ss["custom_msg"] = ("success", f"已加入「{name}」")

    ss["cust_name"] = ""
    ss["cust_teacher"] = ""
    ss["cust_room"] = ""
    ss["cust_credit"] = 2.0
    ss["cust_days"] = []


@st.cache_data
def search(keyword):
    return sch.search_courses(base_courses, keyword)


def next_page():
    current_page = st.session_state["pages"]
    max_page = st.session_state["total_course"]
    if (current_page + 1) * 30 < max_page:
        st.session_state["pages"] += 1


def last_page():
    current_page = st.session_state["pages"]
    if current_page > 0:
        st.session_state["pages"] -= 1

tab_search, tab_custom, tab_table = st.tabs(["搜尋課程", "自訂課程", "我的課表"])

with tab_search:
    keyword = st.text_input("輸入課名（中文或英文）")
    results = search(keyword)

    total_course = len(results)
    st.write(f"找到 {total_course} 筆")
    if keyword and keyword != st.session_state["input"]:
        st.session_state["input"] = keyword
        st.session_state["total_course"] = total_course
        st.session_state["pages"] = 0
    
    if results:
        current_page = st.session_state["pages"]
        max_page = st.session_state["total_course"]
        exhausted = False
        if (current_page + 1) * 30 < max_page:
            last_data = (current_page + 1) * 30
        else:
            last_data = max_page
            exhausted = True

        st.write(f"顯示 {current_page * 30 + 1} 到 {last_data} 筆資料")

        for c in results[current_page * 30 : last_data]:
            code = c["科號"]
            with st.container(border=True):
                st.markdown(f"**{c['課名']}**　{c['英文名']}")
                time_text = (
                    "、".join(f"週{d}第{', '.join(p)}節" for d, p in c["時段"].items())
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
        st.button("下一頁", on_click = next_page, disabled = exhausted)
        st.button("上一頁", on_click = last_page, disabled = current_page <= 0)

with tab_table:
    mine = st.session_state.my_courses
    if not mine:
        st.info("還沒有加入任何課程，先去搜尋吧。")
    else:
        st.write(f"已選 {len(mine)} 門課，共 {sch.total_credits(mine, courses):g} 學分")

        days, periods, _ = sch.build_grid_data(mine, courses)
        st.markdown(build_table_html(days, periods, mine, courses), unsafe_allow_html=True)

        st.subheader("已選課程")
        for code in mine:
            c = courses[code]
            col1, col2 = st.columns([5, 1])
            tag = "（自訂）" if code.startswith(CUSTOM_PREFIX) else ""
            col1.write(f"{c['課名']}{tag}｜{c['老師'] or '無老師'}｜{c['教室'] or '無教室'}")
            col2.button("移除", key=f"rm_{code}", on_click=remove_course, args=(code,))

with tab_custom:
    st.caption("自行新增不在課程資料裡的課程（例如社團、打工、補習），會直接加入我的課表。")
    st.text_input("課名", key="cust_name")
    col_a, col_b, col_c = st.columns(3)
    col_a.text_input("老師（選填）", key="cust_teacher")
    col_b.text_input("教室（選填）", key="cust_room")
    col_c.number_input("學分", min_value=0.0, step=0.5, value=2.0, key="cust_credit")

    st.multiselect(
        "上課星期（選填）",
        DAY_OPTIONS,
        key="cust_days",
        format_func=lambda d: f"週{d}",
    )
    for d in sorted(st.session_state["cust_days"], key=day_sort_key):
        st.multiselect(
            f"週{d} 的節次",
            list(PERIOD_TIMES),
            key=f"cust_p_{d}",
            format_func=lambda p: f"第{p}節 ({PERIOD_TIMES[p]})",
        )

    st.button("加入自訂課程", on_click=add_custom_course)

    msg = st.session_state.get("custom_msg")
    if msg:
        getattr(st, msg[0])(msg[1])