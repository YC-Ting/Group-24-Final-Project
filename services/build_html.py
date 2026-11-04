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
    # 每格內容：加粗課名 + 換行 + 教室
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
