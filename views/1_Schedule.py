import uuid
import time
import streamlit as st

from services.i18n import course_title, translate, weekday

from services import build_html, campus_profiles, update_course, user_store
from services import schedule as sch
from services.calendar_ui import render_groups, render_overview
from services.profile_ui import load_current_profile
from postgrest.exceptions import APIError
from services.ui import login_prompt, page_header
from services.presence_runtime import logout_and_hide

PERIOD_TIMES = sch.PERIOD_TIMES

CUSTOM_PREFIX = "custom-"
DAY_ORDER = ["一", "二", "三", "四", "五", "六", "日", "M", "T", "W", "R", "F", "S", "U"]


def persist():
    ss = st.session_state
    user_store.save(ss["owner"], ss["my_courses"], ss["custom"])
    ss["schedule_revision"] = time.time()


def add_custom_course(name: str,
                      cust_room: str,
                      cust_teacher: str,
                      cust_credit: float,
                      cust_days: list,
                      cust_period: dict):
    ss = st.session_state
    if not name:
        ss["custom_msg"] = ("error", translate("請輸入課名"))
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
        "course_english_name": "",
        "course_teacher_name": cust_teacher.strip(),
        "course_credits": cust_credit,
        "course_classroom": cust_room.strip(),
        "course_time": slots,
    }
    ss["custom"][code] = course
    total_courses[code] = course

    conflicts = sch.find_conflicts(code, ss["my_courses"], total_courses)
    ss["my_courses"].append(code)
    persist()

    if conflicts:
        ss["custom_msg"] = ("warning", translate("已加入「{0}」，但與以下課程衝堂：", name) + "、".join(conflicts))
    else:
        ss["custom_msg"] = ("success", translate("已加入「{0}」", name))


def add_course(code):
    st.session_state["my_courses"].append(code)
    persist()


def remove_course(code):
    ss = st.session_state
    ss["my_courses"].remove(code)
    if code.startswith(CUSTOM_PREFIX):
        ss["custom"].pop(code, None)
    persist()


def day_sort_key(d):
    return DAY_ORDER.index(d) if d in DAY_ORDER else len(DAY_ORDER)


@st.cache_data
def get_courses():
    return sch.load_courses()


def _defaults():
    return {
        "course_name": "",
        "course_english_name": "",
        "course_credits": 0,
        "course_teacher_name": "",
        "course_classroom": "",
        "course_time": {},
    }


def normalize_courses(courses):
    fixed, broken = {}, []
    for code, c in courses.items():
        if not isinstance(c, dict):
            broken.append(code)
            continue
        full = {**_defaults(), **c, "course_id": c.get("course_id", code)}
        if not isinstance(full["course_time"], dict):
            full["course_time"] = {}
        if any(k not in c for k in _defaults()):
            broken.append(code)
        fixed[code] = full
    return fixed, broken


def next_page():
    current_page = st.session_state["pages"]
    max_page = st.session_state["found_course_len"]
    if (current_page + 1) * 30 < max_page:
        st.session_state["pages"] += 1


def last_page():
    current_page = st.session_state["pages"]
    if current_page > 0:
        st.session_state["pages"] -= 1


page_header("SCHEDULE", "行事曆", "查看行程、課表與好友共同空檔")
if not st.user.is_logged_in:
    login_prompt("把課程排得剛剛好", "登入後即可儲存課表、搜尋課程並加入自訂活動。")
    st.stop()

profile_db, email, profile = load_current_profile()

if update_course.update():
    st.write(translate("第一次使用，更新資料可能比較久"))
    st.cache_data.clear()

try:
    raw_courses = get_courses()
except FileNotFoundError:
    st.error(translate("找不到課程資料：{0}", sch.COURSE_FILE))
    st.stop()


base_courses, broken_codes = normalize_courses(raw_courses)

# 第一次進or換帳號就重新讀取資料
if st.session_state.get("owner") != email:
    saved, custom = user_store.load(email)
    valid = {**base_courses, **custom}
    st.session_state["custom"] = custom
    st.session_state["my_courses"] = [c for c in saved if c in valid]
    st.session_state["owner"] = email

total_courses = {**base_courses, **st.session_state["custom"]}

DAY_OPTIONS = sorted(
    {d for c in base_courses.values() for d in c["course_time"].keys()}, key=day_sort_key
) or DAY_ORDER[:7]

if "input" not in st.session_state:
    st.session_state["input"] = None


@st.cache_data
def search(keyword):
    return sch.search_courses(base_courses, keyword)


def render_friend_timetable():
    if profile is None:
        st.page_link("views/Profile.py", label=translate("建立個人檔案"))
        return
    try:
        confirmed, _, _ = campus_profiles.friend_connections(profile_db, profile["id"])
        friends = campus_profiles.profiles_by_id(profile_db, confirmed, False)
        if not friends:
            st.caption(translate("還沒有好友。"))
            return
        selected = st.selectbox(
            translate("選擇好友"), sorted(friends, key=lambda key: (friends[key]["name"], key)), index=None,
            placeholder=translate("選擇好友"), format_func=lambda key: f"{friends[key]['name']} · {friends[key]['friend_code']}",
        )
        if selected is None:
            return
        courses = campus_profiles.friend_schedule(profile_db, profile["id"], selected)
    except APIError:
        st.error(translate("課表暫時無法載入。"))
        return
    if courses is None:
        st.info(translate("這位好友尚未開放課表。"))
    elif not courses:
        st.caption(translate("目前沒有課程。"))
    else:
        by_code = {course["course_id"]: course for course in courses}
        days, periods = sch.build_grid_data(list(by_code), by_code)
        if not days or not periods:
            st.caption(translate("無固定上課時間"))
        else:
            st.html(build_html.build_table_html(days, periods, list(by_code), by_code))


def render_timetable():
    summary_1, summary_2 = st.columns(2)
    summary_1.metric(translate("已選課程"), translate("{0} 門", len(st.session_state['my_courses'])))
    summary_2.metric(translate("本學期學分"), translate("{0:g} 學分", sch.total_credits(st.session_state['my_courses'], total_courses)))

    with st.expander(translate("帳號：{0}", email)):
        if broken_codes:
            st.warning(translate("{0} 筆課程資料欄位不完整，已補上預設值。", len(broken_codes)))
        st.button(translate("登出"), on_click=logout_and_hide)

    tab_table, tab_search, tab_custom, tab_friends = st.tabs([translate("每週課表"), translate("搜尋課程"), translate("自訂課程"), translate("好友課表")])

    with tab_search:
        keyword = st.text_input(translate("輸入課名（中文或英文）"))
        results = search(keyword)

        found_course_len = len(results)
        st.caption(translate("找到 {0} 筆課程", found_course_len))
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

            st.write(translate("顯示 {0} 到 {1} 筆資料", current_page * 30 + 1, last_data))

            for c in results[current_page * 30: last_data]:
                code = c["course_id"]
                with st.container(border=True):
                    st.markdown(f"**{c['course_name']}**　{c['course_english_name']}")
                    time_text = (
                        " · ".join(translate("{0} · 第{1}節", weekday(d), ", ".join(p)) for d, p in c["course_time"].items())
                        if c["course_time"] else translate("無固定上課時間")
                    )
                    st.caption(
                        translate("{0}｜{1}｜{2} 學分｜{3}｜{4}", code, c["course_teacher_name"], c["course_credits"],
                           c["course_classroom"] or translate("無教室"), time_text)
                    )

                    if code in st.session_state["my_courses"]:
                        st.button(translate("已加入"), key=f"added_{code}", disabled=True)
                    else:
                        conflicts = sch.find_conflicts(code, st.session_state["my_courses"], total_courses)
                        if conflicts:
                            st.warning(translate("與以下課程衝堂：") + "、".join(conflicts))
                        st.button(
                            translate("仍要加入") if conflicts else translate("加入課表"),
                            key=f"add_{code}",
                            on_click=add_course,
                            args=(code,),
                        )
            st.button(translate("下一頁"), on_click=next_page, disabled=last_data == max_page)
            st.button(translate("上一頁"), on_click=last_page, disabled=current_page <= 0)

    with tab_table:
        my_courses = st.session_state["my_courses"]
        if not my_courses:
            st.info(translate("還沒有加入任何課程，先去搜尋吧。"))
        else:
            st.write(translate("已選 {0} 門課，共 {1:g} 學分", len(my_courses), sch.total_credits(my_courses, total_courses)))

            days, periods = sch.build_grid_data(my_courses, total_courses)
            days.sort(key=day_sort_key)
            st.markdown(build_html.build_table_html(days, periods, my_courses, total_courses), unsafe_allow_html=True)

            st.subheader(translate("已選課程"))
            for code in my_courses:
                c = total_courses[code]
                tag = translate("（自訂）") if code.startswith(CUSTOM_PREFIX) else ""
                with st.container(border=True):
                    col1, col2 = st.columns([3, 1], vertical_alignment="center")
                    col1.markdown(f"**{course_title(c)}{tag}**")
                    col1.caption(f"{c['course_teacher_name'] or translate("無老師")} · {c['course_classroom'] or translate("無教室")}")
                    col2.button(translate("移除"), key=f"rm_{code}", on_click=remove_course, args=(code,))

    with tab_custom:
        st.caption(translate("自行新增不在課程資料裡的課程（例如社團、打工、補習），會直接加入我的課表。"))
        cust_name = st.text_input(translate("課名"))
        col_a, col_b, col_c = st.columns(3)
        cust_teacher = col_a.text_input(translate("老師（選填）"))
        cust_room = col_b.text_input(translate("教室（選填）"))
        cust_credit = col_c.number_input(translate("學分"), min_value=0.0, step=0.5, value=2.0)

        cust_days = st.multiselect(
            translate("上課星期（選填）"),
            DAY_OPTIONS,
            format_func={day: weekday(day) for day in DAY_OPTIONS}.__getitem__,
        )
        cust_days.sort(key=day_sort_key)

        cust_period = dict()
        for d in cust_days:
            temp = st.multiselect(
                translate("{0}的節次", weekday(d)),
                list(PERIOD_TIMES),
                format_func={p: translate("第{0}節 ({1})", p, span) for p, span in PERIOD_TIMES.items()}.__getitem__,
            )
            cust_period[f"cust_p_{d}"] = temp

        st.button(translate("加入自訂課程"), on_click=add_custom_course, args=(cust_name, cust_room, cust_teacher, cust_credit, cust_days, cust_period))

        msg = st.session_state.pop("custom_msg", None)
        if msg:
            getattr(st, msg[0])(msg[1])


    with tab_friends:
        render_friend_timetable()


SECTIONS = {"overview": translate("行程總覽"), "timetable": translate("課表"), "groups": translate("揪團")}
section = st.segmented_control(
    translate("行事曆"), list(SECTIONS), required=True, default="overview",
    format_func=SECTIONS.__getitem__, key="calendar_section",
    label_visibility="collapsed", width="stretch",
)
if section == "overview":
    render_overview(profile, [total_courses[code] for code in st.session_state["my_courses"]])
elif section == "timetable":
    render_timetable()
else:
    render_groups(profile, base_courses)
