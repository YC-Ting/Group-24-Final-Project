"""把課表與自訂行程轉成 iCalendar（.ics），給 Google 日曆、Apple 行事曆匯入或訂閱。

課程以「每週重複、到學期最後一個上課日」表示，連假與校定放假日用 EXDATE 排除，
所以手機上只會看到真正要上課的那幾天。每個事件的 UID 固定，重新匯入或訂閱更新時
會覆蓋舊的事件，不會重複出現。
"""

from datetime import date, datetime, timedelta, timezone

from services.schedules.calendar_model import DAY_MINUTES, TEACHING_TERMS, class_intervals
from services.schedules.schedule import DAY_ORDER

TZID = "Asia/Taipei"
TAIPEI = timezone(timedelta(hours=8))
PRODID = "-//NTHU Friends//Timetable//ZH-TW"
RRULES = {"daily": "FREQ=DAILY", "weekly": "FREQ=WEEKLY", "biweekly": "FREQ=WEEKLY;INTERVAL=2", "monthly": "FREQ=MONTHLY"}
VTIMEZONE = ("BEGIN:VTIMEZONE", f"TZID:{TZID}", "BEGIN:STANDARD", "DTSTART:19700101T000000",
             "TZOFFSETFROM:+0800", "TZOFFSETTO:+0800", "TZNAME:CST", "END:STANDARD", "END:VTIMEZONE")


def escape(text):
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def fold(line):
    """RFC 5545：每行最多 75 個位元組，續行以一個空白開頭；不能把中文字切成兩半。"""
    parts, current, size = [], "", 0
    for character in line:
        width = len(character.encode("utf-8"))
        if size + width > (75 if not parts else 74):
            parts.append(current)
            current, size = "", 0
        current += character
        size += width
    parts.append(current)
    return "\r\n ".join(parts)


def local(day, minutes):
    moment = datetime(day.year, day.month, day.day) + timedelta(minutes=minutes)
    return moment.strftime("%Y%m%dT%H%M%S")


def utc_end_of(day):
    """台北時間當天 23:59:59 換成 UTC（DTSTART 有 TZID 時，UNTIL 必須是 UTC）。"""
    moment = datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=TAIPEI).astimezone(timezone.utc)
    return moment.strftime("%Y%m%dT%H%M%SZ")


def current_term(today):
    """還沒結束的學期中最早的一個；都結束了就用最後一個。"""
    upcoming = sorted((term for term in TEACHING_TERMS.items() if term[1][1] >= today), key=lambda term: term[1][0])
    return upcoming[0] if upcoming else max(TEACHING_TERMS.items(), key=lambda term: term[1][1])


def course_events(course, today, title=None, location=None):
    """一門課的每個上課時段各是一個每週重複事件。"""
    code = str(course.get("course_id", ""))
    term_key, (first, last, holidays) = (
        (code[:5], TEACHING_TERMS[code[:5]]) if code[:5] in TEACHING_TERMS else current_term(today))
    title = title or course.get("course_name", "")
    location = course.get("course_classroom", "") if location is None else location
    teacher = course.get("course_teacher_name", "")
    events = []
    for weekday_index, weekday in enumerate(DAY_ORDER):
        start_day = first + timedelta(days=(weekday_index - first.weekday()) % 7)
        if start_day > last:
            continue
        skipped = sorted(day for day in holidays if day.weekday() == weekday_index and start_day <= day <= last)
        for start, end in class_intervals(course, weekday, merge_consecutive=True):
            lines = [
                "BEGIN:VEVENT", f"UID:course-{code}-{term_key}-{weekday_index}-{start}@nthu-friends",
                f"SUMMARY:{escape(title)}",
                f"DTSTART;TZID={TZID}:{local(start_day, start)}", f"DTEND;TZID={TZID}:{local(start_day, end)}",
                f"RRULE:FREQ=WEEKLY;UNTIL={utc_end_of(last)}",
            ]
            if skipped:
                lines.append(f"EXDATE;TZID={TZID}:" + ",".join(local(day, start) for day in skipped))
            if location:
                lines.append(f"LOCATION:{escape(location)}")
            if teacher:
                lines.append(f"DESCRIPTION:{escape(teacher)}")
            lines += ["CATEGORIES:NTHU", "END:VEVENT"]
            events.append(lines)
    return events


def custom_event(event):
    first = date.fromisoformat(event["event_date"])
    start, end = int(event["start_minute"]), int(event["end_minute"])
    lines = ["BEGIN:VEVENT", f"UID:event-{event['id']}@nthu-friends", f"SUMMARY:{escape(event['title'])}"]
    if start == 0 and end == DAY_MINUTES:
        lines += [f"DTSTART;VALUE=DATE:{first:%Y%m%d}", f"DTEND;VALUE=DATE:{first + timedelta(days=1):%Y%m%d}"]
    else:
        lines += [f"DTSTART;TZID={TZID}:{local(first, start)}", f"DTEND;TZID={TZID}:{local(first, end)}"]
    rule = RRULES.get(event.get("recurrence"))
    if rule:
        until = event.get("repeat_until")
        lines.append("RRULE:" + rule + (f";UNTIL={utc_end_of(date.fromisoformat(until))}" if until else ""))
    lines.append("END:VEVENT")
    return lines


def calendar(courses, events, today, name="NTHU Friends", now=None):
    """courses：課程 dict（可先經 course_display 加上 display_name / display_classroom）。"""
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{escape(name)}", f"X-WR-TIMEZONE:{TZID}",
             # 訂閱時建議日曆 App 多久重新抓一次（Google 日曆會自己決定，通常數小時到一天）
             "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H", *VTIMEZONE]
    for course in courses:
        for event in course_events(course, today, course.get("display_name"), course.get("display_classroom")):
            lines += [event[0], f"DTSTAMP:{stamp}", *event[1:]]
    for event in events:
        block = custom_event(event)
        lines += [block[0], f"DTSTAMP:{stamp}", *block[1:]]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"
