"""Calendar intervals use local Taipei dates and minutes within each day."""

from dataclasses import dataclass
from datetime import date, timedelta

from services.schedules.schedule import DAY_MAP, DAY_ORDER, PERIOD_TIMES


DAY_MINUTES = 1440
RECURRENCES = {"once": "一次性", "daily": "每天", "weekly": "每週", "biweekly": "每兩週", "monthly": "每月"}

# https://dgaa.site.nthu.edu.tw/var/file/209/1209/img/275/2026-2027calendar_20260916.pdf
# Course data describes regular slots, so show no inferred class during exam weeks.
TEACHING_TERMS = {
    "11510": (date(2026, 9, 7), date(2026, 12, 20), {
        date(2026, 9, 25), date(2026, 9, 28), date(2026, 10, 9), date(2026, 10, 10),
        date(2026, 10, 25), date(2026, 10, 26), date(2026, 11, 11),
    }),
    "11520": (date(2027, 2, 15), date(2027, 5, 30), {
        date(2027, 2, 28), date(2027, 3, 1), date(2027, 4, 4), date(2027, 4, 5),
        date(2027, 4, 6), date(2027, 4, 7), date(2027, 4, 30), date(2027, 5, 1),
    }),
}


@dataclass(frozen=True)
class Block:
    start: int
    end: int
    title: str = ""
    kind: str = "once"
    detail: str = ""
    event_id: str = ""  # 自訂行程的 id，前端點擊區塊時用來開啟編輯


def week_start(day):
    return day - timedelta(days=day.weekday())


def minute(text):
    hour, minute_of_hour = map(int, text.split(":"))
    return hour * 60 + minute_of_hour


def clock(value):
    return f"{(value // 60):02d}:{(value % 60):02d}"


def class_intervals(course, weekday, merge_consecutive=False):
    """某門課在星期 weekday（「一」…「日」）的上課時段，回傳 [(開始分鐘, 結束分鐘)]。"""
    slots = course.get("course_time") or {}
    selected = {
        p.lower()
        for key, periods in slots.items() if DAY_MAP.get(key, key) == weekday
        for p in periods if p.lower() in PERIOD_TIMES
    }
    intervals = []
    previous_index = -2
    for index, (period, span) in enumerate(PERIOD_TIMES.items()):
        if period not in selected:
            continue
        start, end = map(minute, span.split("-"))
        if merge_consecutive and index == previous_index + 1:
            intervals[-1] = (intervals[-1][0], end)
        else:
            intervals.append((start, end))
        previous_index = index
    return intervals


def class_blocks(day, courses, display_title=lambda course: course["course_name"], *, merge_consecutive=False):
    weekday = DAY_ORDER[day.weekday()]
    blocks = []
    for course in courses:
        term = TEACHING_TERMS.get(course.get("course_id", "")[:5])
        if term and (not term[0] <= day <= term[1] or day in term[2]):
            continue
        blocks.extend(Block(start, end, display_title(course), "course", course.get("course_classroom") or "")
                      for start, end in class_intervals(course, weekday, merge_consecutive))
    return blocks


def _occurs(day, first, recurrence, until):
    if day < first or (until is not None and day > until):
        return False
    if recurrence == "monthly":
        return day.day == first.day
    days = (day - first).days
    return days == 0 if recurrence == "once" else days % {"daily": 1, "weekly": 7, "biweekly": 14}[recurrence] == 0


def event_blocks(day, events):
    for event in events:
        first = date.fromisoformat(event["event_date"])
        until = date.fromisoformat(event["repeat_until"]) if event["repeat_until"] else None
        start, end = event["start_minute"], event["end_minute"]
        recurrence = event["recurrence"]
        kind = "once" if recurrence == "once" else "recurring"
        if end > DAY_MINUTES and _occurs(day - timedelta(days=1), first, recurrence, until):
            yield Block(0, end - DAY_MINUTES, event.get("title", ""), kind, event_id=str(event.get("id") or ""))
        if _occurs(day, first, recurrence, until):
            yield Block(start, min(end, DAY_MINUTES), event.get("title", ""), kind, event_id=str(event.get("id") or ""))


# 節與節之間的下課最長 20 分鐘（例如第二、三節之間、午休後）
CLASS_BREAK_MINUTES = 20


def bridge_class_breaks(blocks, gap=CLASS_BREAK_MINUTES):
    """把節數相連的課（不論是不是同一門）之間的下課併起來，視為一直在上課。"""
    merged = []
    for block in sorted(blocks, key=lambda b: b.start):
        if merged and block.start - merged[-1].end <= gap:
            last = merged[-1]
            merged[-1] = Block(last.start, max(last.end, block.end), last.title, last.kind)
        else:
            merged.append(block)
    return merged


def common_free(blocks, start=0, end=DAY_MINUTES):
    """Return the complement of the union of all members' busy intervals."""
    free = []
    cursor = start
    for block in sorted(blocks, key=lambda b: b.start):
        if block.end <= cursor:
            continue
        if block.start >= end:
            break
        if block.start > cursor:
            free.append(Block(cursor, block.start, kind="free"))
        cursor = max(cursor, block.end)
    if cursor < end:
        free.append(Block(cursor, end, kind="free"))
    return free


def layout_blocks(blocks):
    """Place simultaneous events side by side and reset columns after each cluster."""
    columns = []
    cluster = []
    for block in sorted(blocks, key=lambda b: (b.start, -b.end)):
        if columns and block.start >= max(columns):
            yield from ((item, lane, len(columns)) for item, lane in cluster)
            columns, cluster = [], []
        lane = next((index for index, end in enumerate(columns) if end <= block.start), len(columns))
        if lane == len(columns):
            columns.append(block.end)
        else:
            columns[lane] = block.end
        cluster.append((block, lane))
    yield from ((item, lane, len(columns)) for item, lane in cluster)
