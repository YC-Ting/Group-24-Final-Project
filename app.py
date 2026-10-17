import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------- 路徑 ----------
BASE_DIR = Path(__file__).parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"
SAVE_FILE = BASE_DIR / "data" / "my_schedule.json"

# ---------- 常數 ----------
DAY_MAP = {"M": "一", "T": "二", "W": "三", "R": "四", "F": "五", "S": "六", "U": "日"}
DAY_ORDER = ["一", "二", "三", "四", "五", "六", "日"]
PERIOD_ORDER = ["1", "2", "3", "4", "n", "5", "6", "7", "8", "9", "a", "b", "c"]


# ---------- 資料清理 ----------
def parse_schedule(raw):
    """逐行解析，支援多間教室、多個時段"""
    rooms, slots = [], []
    for line in raw.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        room = parts[0].strip()
        time_str = parts[1] if len(parts) > 1 else ""
        if room and room not in rooms:
            rooms.append(room)
        for day, period in re.findall(r"([MTWRFSU])([0-9a-zA-Z])", time_str):
            slot = (DAY_MAP[day], period.lower())
            if slot not in slots:
                slots.append(slot)
    return "、".join(rooms), slots


def get_teachers(raw):
    lines = [l for l in raw.strip().split("\n") if l.strip()]
    return "、".join(l.split("\t")[0] for l in lines)


@st.cache_data
def load_courses():
    with open(COURSE_FILE, encoding="utf-8") as f:
        data = json.load(f)

    courses = {}
    for c in data:
        if c["停開註記"].strip():  # 過濾停開的課
            continue
        room, slots = parse_schedule(c["教室與上課時間"])
        courses[c["科號"]] = {
            "科號": c["科號"],
            "課名": c["課程中文名稱"],
            "英文名": c["課程英文名稱"],
            "學分": c["學分數"],
            "老師": get_teachers(c["授課教師"]),
            "教室": room,
            "時段": slots,
        }
    return courses


# ---------- 課表存取 ----------
def load_saved():
    if SAVE_FILE.exists():
        with open(SAVE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_schedule():
    with open(SAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(st.session_state.my_courses, f, ensure_ascii=False)


def add_course(code):
    st.session_state.my_courses.append(code)
    save_schedule()


def remove_course(code):
    st.session_state.my_courses.remove(code)
    save_schedule()


def find_conflicts(code, courses):
    """回傳和新課衝堂的課名清單"""
    new_slots = set(courses[code]["時段"])
    conflicts = []
    for other in st.session_state.my_courses:
        if new_slots & set(courses[other]["時段"]):
            conflicts.append(courses[other]["課名"])
    return conflicts


# ---------- 週課表 ----------
def build_grid(courses):
    cell = {}
    for code in st.session_state.my_courses:
        c = courses[code]
        for day, period in c["時段"]:
            cell.setdefault((day, period), []).append(c["課名"])

    used_days = {d for d, _ in cell}
    days = [d for d in DAY_ORDER if d in ("一", "二", "三", "四", "五") or d in used_days]
    periods = [p for p in PERIOD_ORDER if any((d, p) in cell for d in days) or p in "123456789"]
    # 萬一出現我沒列到的節次代碼，也補進來
    extra = sorted({p for _, p in cell} - set(PERIOD_ORDER))
    periods += extra

    df = pd.DataFrame(
        [["\n".join(cell.get((d, p), [])) for d in days] for p in periods],
        index=[f"第{p}節" for p in periods],
        columns=[f"週{d}" for d in days],
    )
    return df


# ---------- 頁面 ----------
st.set_page_config(page_title="Campus & Daily Life Assistant", page_icon="🎓")
st.title("🎓 Campus & Daily Life Assistant")

try:
    courses = load_courses()
except FileNotFoundError:
    st.error(f"找不到課程資料：{COURSE_FILE}")
    st.stop()

if "my_courses" not in st.session_state:
    saved = load_saved()
    st.session_state.my_courses = [c for c in saved if c in courses]

tab_search, tab_table = st.tabs(["🔍 搜尋課程", "📅 我的課表"])

# --- 搜尋 ---
with tab_search:
    keyword = st.text_input("輸入課名（中文或英文）").strip().lower()

    if keyword:
        results = [
            c for c in courses.values()
            if keyword in c["課名"].lower() or keyword in c["英文名"].lower()
        ]
        st.write(f"找到 {len(results)} 筆" + ("（只顯示前 30 筆）" if len(results) > 30 else ""))

        for c in results[:30]:
            with st.container(border=True):
                st.markdown(f"**{c['課名']}**　{c['英文名']}")
                if c["時段"]:
                    time_text = " ".join(f"週{d}第{p}節" for d, p in c["時段"])
                else:
                    time_text = "無固定上課時間"
                st.caption(
                    f"{c['科號']}｜{c['老師']}｜{c['學分']} 學分｜{c['教室'] or '無教室'}｜{time_text}"
                )

                code = c["科號"]
                if code in st.session_state.my_courses:
                    st.button("已加入", key=f"added_{code}", disabled=True)
                else:
                    conflicts = find_conflicts(code, courses)
                    if conflicts:
                        st.warning("與以下課程衝堂：" + "、".join(conflicts))
                    st.button(
                        "仍要加入" if conflicts else "加入課表",
                        key=f"add_{code}",
                        on_click=add_course,
                        args=(code,),
                    )

# --- 課表 ---
with tab_table:
    if not st.session_state.my_courses:
        st.info("還沒有加入任何課程，先去搜尋吧。")
    else:
        total = sum(
            float(courses[c]["學分"] or 0) for c in st.session_state.my_courses
        )
        st.write(f"已選 {len(st.session_state.my_courses)} 門課，共 {total:g} 學分")

        st.dataframe(build_grid(courses), use_container_width=True)

        st.subheader("已選課程")
        for code in st.session_state.my_courses:
            c = courses[code]
            col1, col2 = st.columns([5, 1])
            col1.write(f"{c['課名']}｜{c['老師']}｜{c['教室'] or '無教室'}")
            col2.button("移除", key=f"rm_{code}", on_click=remove_course, args=(code,))