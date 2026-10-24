import json
import re

from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"
SAVE_FILE = BASE_DIR / "data" / "my_schedule.json"

DAY_MAP = {"M": "一", "T": "二", "W": "三", "R": "四", "F": "五", "S": "六", "U": "日"}
DAY_ORDER = ["一", "二", "三", "四", "五", "六", "日"]
PERIOD_ORDER = ["1", "2", "3", "4", "n", "5", "6", "7", "8", "9", "a", "b", "c", "d"]


def parse_schedule(raw):
    """逐行解析，支援多間教室、多個時段"""
    rooms = []
    slots: dict[str, list] = dict()
    for line in raw.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        room = parts[0].strip()
        time_str = parts[1] if len(parts) > 1 else ""
        if room and room not in rooms:
            rooms.append(room)
        for day, period in re.findall(r"([MTWRFSU])([0-9a-zA-Z])", time_str):
            if not DAY_MAP[day] in slots:
                slots[DAY_MAP[day]] = [period]
            else:
                slots[DAY_MAP[day]].append(period)
    return "、".join(rooms), slots


def get_teachers(raw):
    lines = [l for l in raw.strip().split("\n") if l.strip()]
    return "、".join(l.split("\t")[0] for l in lines)


def load_courses():
    """讀取並清理課程資料，回傳 {科號: 課程dict}"""
    with open(COURSE_FILE, encoding="utf-8") as f:
        data = json.load(f)

    courses = {}
    for c in data:
        if c["停開註記"].strip():
            continue
        room, slots = parse_schedule(c["教室與上課時間"])
        courses[c["科號"]] = {
            "course_id": c["科號"],
            "course_name": c["課程中文名稱"],
            "course_english_name": c["課程英文名稱"],
            "course_credits": c["學分數"],
            "course_teacher_name": get_teachers(c["授課教師"]),
            # "language_inclass" : c["授課語言"], #uncomment when needed
            # "enrollment_explanation" : c["不可加簽說明"], #uncomment when needed
            "course_classroom": room,
            "course_time": slots
        }
    return courses


def search_courses(courses, keyword):
    keyword = keyword.strip().lower()
    if not keyword:
        return []
    return [
        c for c in courses.values()
        if keyword in c["course_name"].lower() or keyword in c["course_english_name"].lower()
    ]


def load_saved(courses):
    """讀取已存的課表，並過濾掉已不存在的科號"""
    if SAVE_FILE.exists():
        with open(SAVE_FILE, encoding="utf-8") as f:
            return [c for c in json.load(f) if c in courses]
    return []


def save_schedule(my_courses):
    with open(SAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(my_courses, f, ensure_ascii=False)


def find_conflicts(code, my_courses, courses):
    """回傳和新課衝堂的課名清單"""
    new_slots = courses[code]["course_time"]
    return [
        courses[other]["course_name"]
        for other in my_courses
        if any(set(new_slots[i]) & set(courses[other]["course_time"][i]) for i in set(new_slots.keys()) & set(courses[other]["course_time"].keys())) # just becuase list doesn't have & operand
    ]


def build_grid_data(my_courses, courses):
    """回傳 (days, periods, cell)，cell[(星期, 節次)] = [課名...]"""
    cell = {}
    for code in my_courses:
        c = courses[code]
        for day, periods in c["course_time"].items():
            for period in periods:
                cell.setdefault((day, period), []).append(c["course_name"])

    contain_period = {p for _, p in cell}
    x = max(contain_period, key = lambda p: PERIOD_ORDER.index(p) if p in PERIOD_ORDER else -1, default = -1)
    used_days = {d for d, _ in cell}
    y = max(used_days, key = lambda d: DAY_ORDER.index(d) if d in DAY_ORDER else -1, default = -1)
    days = DAY_ORDER[: DAY_ORDER.index(y) + 1]
    periods = [p for p in PERIOD_ORDER if p in PERIOD_ORDER[: PERIOD_ORDER.index(x) + 1] or any((d, p) in cell for d in days)]
    periods += sorted(contain_period - set(PERIOD_ORDER))
    return days, periods#, cell


def total_credits(my_courses, courses):
    return sum(int(courses[c]["course_credits"]) or 0 for c in my_courses)
