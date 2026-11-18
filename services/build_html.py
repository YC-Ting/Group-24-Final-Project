import html

from collections import defaultdict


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


def period_header(p):
    t = PERIOD_TIMES.get(str(p))
    return f"第{p}節<br>{t}" if t else f"第{p}節"


def build_table_html(days, periods, my_courses, courses):
    # Desktop weekly grid and a readable day-by-day agenda for narrow screens.
    grid = defaultdict(list)
    for code in my_courses:
        c = courses[code]
        name = html.escape(str(c["course_name"]))
        room = html.escape(str(c["course_classroom"] or "無教室"))
        for d, ps in c["course_time"].items():
            for p in ps:
                grid[(d, p)].append(f"<b>{name}</b><br>{room}")

    head = "<tr><th></th>" + "".join(f"<th>週{d}</th>" for d in days) + "</tr>"
    rows = []
    for p in periods:
        tds = "".join(
            f"<td>{'<hr>'.join(grid.get((d, p), []))}</td>" for d in days
        )
        rows.append(f"<tr><th>{period_header(p)}</th>{tds}</tr>")

    mobile_days = []
    period_order = {period: index for index, period in enumerate(PERIOD_TIMES)}
    for day in days:
        entries = []
        for code in my_courses:
            course = courses[code]
            slots = course["course_time"].get(day, [])
            if not slots:
                continue
            first = min((period_order.get(str(slot), 100) for slot in slots), default=100)
            times = "、".join(f"第{html.escape(str(slot))}節" for slot in slots)
            entries.append((first, (
                '<div class="sch-lesson">'
                f'<div class="sch-time">{times}</div>'
                f'<strong>{html.escape(str(course["course_name"]))}</strong>'
                f'<span>{html.escape(str(course["course_classroom"] or "無教室"))}</span>'
                '</div>'
            )))
        entries.sort(key=lambda item: item[0])
        lessons = "".join(markup for _, markup in entries) or '<div class="sch-empty">這天沒有課程</div>'
        mobile_days.append(
            f'<section class="sch-day"><div class="sch-day-heading">週{html.escape(str(day))}'
            f'<small>{len(entries)} 門課</small></div>{lessons}</section>'
        )

    style = """
    <style>
    .sch-desktop { overflow-x: auto; }
    .sch { border-collapse: separate; border-spacing: 0; width: 100%; font-size: .84rem; }
    .sch th, .sch td { min-width: 95px; padding: 11px 8px; text-align: center; vertical-align: middle; border-bottom: 1px solid #dce8df; }
    .sch th { background: #e5f1e9; color: #176b58; font-weight: 750; white-space: nowrap; }
    .sch td { background: #fff; color: #18352f; line-height: 1.5; }
    .sch td b { color: #18352f; }
    .sch tr:first-child th:first-child { border-radius: 12px 0 0 0; }
    .sch tr:first-child th:last-child { border-radius: 0 12px 0 0; }
    .sch hr { margin: 8px 0; border: 0; border-top: 1px dashed #cbdcd0; }
    .sch-mobile { display: none; }
    .sch-day { margin-bottom: 13px; padding: 15px; border: 1px solid #dce8df; border-radius: 18px; background: #fff; }
    .sch-day-heading { display: flex; justify-content: space-between; color: #176b58; font-size: 16px; font-weight: 800; }
    .sch-day-heading small { color: #60776d; font-size: 12px; font-weight: 500; }
    .sch-lesson { display: grid; gap: 2px; margin-top: 11px; padding: 11px 13px; border-left: 3px solid #176b58; border-radius: 0 12px 12px 0; background: #f2f7f3; }
    .sch-lesson strong { color: #18352f; font-size: 14px; }
    .sch-lesson span, .sch-time, .sch-empty { color: #60776d; font-size: 12px; }
    .sch-time { color: #176b58; font-weight: 700; }
    @media (max-width: 720px) { .sch-desktop { display: none; } .sch-mobile { display: block; } }
    </style>
    """
    return (
        style
        + f'<div class="sch-desktop"><table class="sch">{head}{"".join(rows)}</table></div>'
        + f'<div class="sch-mobile">{"".join(mobile_days)}</div>'
    )
