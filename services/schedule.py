import json
import re
from functools import lru_cache

from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"

DAY_MAP = {"M": "一", "T": "二", "W": "三", "R": "四", "F": "五", "S": "六", "U": "日"}
DAY_ORDER = ["一", "二", "三", "四", "五", "六", "日"]
PERIOD_ORDER = ["1", "2", "3", "4", "n", "5", "6", "7", "8", "9", "a", "b", "c", "d"]
PERIOD_TIMES = dict(zip(PERIOD_ORDER, (
    "08:00-08:50", "09:00-09:50", "10:10-11:00", "11:10-12:00", "12:10-13:00",
    "13:20-14:10", "14:20-15:10", "15:30-16:20", "16:30-17:20", "17:30-18:20",
    "18:30-19:20", "19:30-20:20", "20:30-21:20", "21:30-22:20",
)))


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


def get_teachers(raw, english=False):
    lines = [l for l in raw.strip().split("\n") if l.strip()]
    names = []
    for line in lines:
        parts = line.split("\t")
        names.append(parts[1].strip() if english and len(parts) > 1 and parts[1].strip() else parts[0].strip())
    return (", " if english else "、").join(names)


def load_courses():
    """讀取並清理課程資料，回傳 {科號: 課程dict}"""
    version = COURSE_FILE.stat()
    return _load_courses(COURSE_FILE, (version.st_mtime_ns, version.st_size, version.st_ino))


@lru_cache(maxsize=1)
def _load_courses(path, version):
    # The version is part of the cache key so a refreshed feed is used by the next request.
    with path.open(encoding="utf-8") as f:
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
            "course_teacher_english_name": get_teachers(c["授課教師"], english=True),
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
        if any(keyword in c.get(field, "").lower()
               for field in ("course_name", "course_english_name", "display_name"))
    ]


# 已選課程的讀寫改由 services/user_store.py 負責（存在 Supabase，依登入帳號區分）


def find_conflicts(code, my_courses, courses):
    """回傳和新課衝堂的課名清單"""
    new_slots = courses[code]["course_time"]
    return [
        courses[other]["course_name"]
        for other in my_courses
        if any(set(new_slots[i]) & set(courses[other]["course_time"][i]) for i in set(new_slots.keys()) & set(courses[other]["course_time"].keys())) # just becuase list doesn't have & operand
    ]


def build_grid_data(my_courses, courses):
    """回傳 (days, periods)"""
    used_days, contain_period = set(), set()
    for code in my_courses:
        c = courses[code]
        for day, periods in c["course_time"].items():
            used_days.add(day)
            contain_period |= set(periods)

    days = DAY_ORDER[:max((DAY_ORDER.index(day) for day in used_days if day in DAY_ORDER), default=-1) + 1]
    periods = PERIOD_ORDER[:max((PERIOD_ORDER.index(p) for p in contain_period if p in PERIOD_ORDER), default=-1) + 1]
    return days, periods


def total_credits(my_courses, courses):
    """加總學分（自訂課程可能是 0.5 這類小數，所以用 float）"""
    return sum(float(courses[c]["course_credits"] or 0) for c in my_courses)
