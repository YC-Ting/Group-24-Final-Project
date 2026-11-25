"""Personal calendar, weekly time grid and group availability screens."""

import html
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
from postgrest.exceptions import APIError

from services.calendar_model import RECURRENCES, class_blocks, clock, event_blocks, layout_blocks, week_start
from services.calendar_store import CalendarStore, calendar_db
from services.i18n import course_title, translate, weekday
from services.schedule import DAY_ORDER


GRID_CSS = (Path(__file__).with_name("calendar_grid.css")).read_text(encoding="utf-8")


def local_today():
    return datetime.now(ZoneInfo("Asia/Taipei")).date()


def _pick_week(key):
    today = local_today()
    current = week_start(today)
    week = st.session_state.setdefault(key, current)
    with st.container(key=f"{key}_controls"):
        previous, date_range, reset, following = st.columns([1, 4, 2, 1], vertical_alignment="center")
    previous.button("‹", key=f"{key}_previous", width="stretch", help=translate("上一週"),
                    on_click=st.session_state.__setitem__, args=(key, week - timedelta(days=7)))
    date_range.markdown(f"**{week:%Y/%m/%d} – {week + timedelta(days=6):%m/%d}**")
    reset.button(translate("今天"), key=f"{key}_today", width="stretch",
                 on_click=st.session_state.__setitem__, args=(key, current))
    following.button("›", key=f"{key}_next", width="stretch", help=translate("下一週"),
                     on_click=st.session_state.__setitem__, args=(key, week + timedelta(days=7)))
    return week


def _weekly_grid(days, start, end, *, availability=False):
    today = local_today()
    hours = (end - start) // 60
    header = ['<div class="cal-axis cal-heading">GMT+8</div>']
    labels = ['<div class="cal-axis cal-all-day">' + html.escape(translate("全天")) + '</div>']
    axis = ['<div class="cal-axis cal-hours">' + "".join(f"<span>{clock(hour)}</span>" for hour in range(start, end, 60)) + "</div>"]
    for day, blocks in days.items():
        active = " cal-today" if day == today else ""
        header.append(f'<div class="cal-heading{active}"><span>{html.escape(weekday(DAY_ORDER[day.weekday()]))}</span>'
                      f'<strong>{day:%m/%d}</strong></div>')
        all_day = [] if availability else [block for block in blocks if (block.start, block.end) == (0, 1440)]
        if not availability:
            labels.append('<div class="cal-all-day">' + "".join(
                f'<span class="cal-chip cal-{block.kind}">{html.escape(block.title)}</span>' for block in all_day
            ) + '</div>')
        entries = []
        for block, lane, lanes in layout_blocks(block for block in blocks if block not in all_day):
            time_range = f"{clock(block.start)}–{clock(block.end)}"
            title = translate("大家都有空") if availability else block.title
            tooltip = html.escape(" · ".join(filter(None, (title, time_range, block.detail))), quote=True)
            pos = (f"top:{(block.start-start)/(end-start):.6%};height:{(block.end-block.start)/(end-start):.6%};"
                   f"left:{lane/lanes:.6%};width:{1/lanes:.6%}")
            entries.append(f'<div class="cal-block cal-{block.kind}" style="{pos}" tabindex="0" title="{tooltip}">'
                           f'<strong>{html.escape(title)}</strong><small>{time_range}</small></div>')
        axis.append('<div class="cal-day">' + "".join(entries) + '</div>')
    grid = "".join(header + ([] if availability else labels) + axis)
    st.html(f"<style>{GRID_CSS}</style><div class=\"cal-scroll\"><div class=\"cal-grid\" "
            f"style=\"--cal-hours:{hours}\">{grid}</div></div>")


def _new_event(store, week):
    today = local_today()
    with st.popover(translate("新增行程"), icon=":material/add:"):
        with st.form("calendar_event"):
            title = st.text_input(translate("行程名稱"), max_chars=80)
            event_date = st.date_input(translate("行程日期"), today if week == week_start(today) else week)
            all_day = st.checkbox(translate("全天"))
            left, right = st.columns(2)
            begin = left.time_input(translate("開始時間"), time(9))
            finish = right.time_input(translate("結束時間"), time(10))
            frequencies = {key: translate(label) for key, label in RECURRENCES.items()}
            repeat = st.selectbox(translate("重複頻率"), list(frequencies), format_func=frequencies.__getitem__)
            until = st.date_input(translate("重複截止日（選填）"), value=None)
            st.caption(translate("結束時間早於開始時間時，行程會延續到隔天。"))
            submit = st.form_submit_button(translate("儲存行程"), type="primary")
        if not submit:
            return
        start, end = (0, 1440) if all_day else (begin.hour * 60 + begin.minute, finish.hour * 60 + finish.minute)
        if not title.strip() or event_date is None or start == end or (repeat != "once" and until and until < event_date):
            st.error(translate("請填寫行程名稱，並確認日期及時間。"))
            return
        store.add_event({"title": title.strip(), "event_date": event_date.isoformat(), "start_minute": start,
                         "end_minute": end + 1440 if end < start else end, "recurrence": repeat,
                         "repeat_until": until.isoformat() if until and repeat != "once" else None})
        st.session_state["calendar_week"] = week_start(event_date)
        st.rerun()


def render_overview(profile, courses):
    week = _pick_week("calendar_week")
    events = []
    if profile is None:
        st.page_link("views/Profile.py", label=translate("建立個人檔案"))
    else:
        try:
            store = CalendarStore(calendar_db(), profile["id"])
            events = store.events(week)
            _new_event(store, week)
            by_id = {event["id"]: event for event in events if any(
                next(event_blocks(week + timedelta(days=offset), (event,)), None) is not None
                for offset in range(7)
            )}
            if by_id:
                with st.expander(translate("管理本週行程")):
                    choice = st.selectbox(translate("選擇行程"), list(by_id), index=None, key="calendar_event_to_remove",
                                          placeholder=translate("選擇行程"), format_func=lambda key: by_id[key]["title"])
                    if choice:
                        with st.popover(translate("刪除行程或整個循環")):
                            if st.button(translate("確認刪除"), key="calendar_delete"):
                                store.delete_event(choice)
                                st.rerun()
        except (APIError, KeyError, ValueError):
            st.warning(translate("行事曆資料暫時無法讀取或儲存。"))
    days = {}
    for offset in range(7):
        day = week + timedelta(days=offset)
        days[day] = [*class_blocks(day, courses, course_title), *event_blocks(day, events)]
    timed = [block for blocks in days.values() for block in blocks if (block.start, block.end) != (0, 1440)]
    start = min(420, min((block.start // 60 * 60 for block in timed), default=420))
    end = max(1380, max(((block.end + 59) // 60 * 60 for block in timed), default=1380))
    st.caption(translate("課表 · 一次性行程 · 循環行程"))
    _weekly_grid(days, start, end)


def render_groups(profile, courses):
    if profile is None:
        st.page_link("views/Profile.py", label=translate("建立個人檔案"))
        return
    try:
        _render_groups(CalendarStore(calendar_db(), profile["id"]), courses)
    except (APIError, KeyError):
        st.error(translate("行事曆資料暫時無法讀取或儲存。"))
    except ValueError as exc:
        st.error(translate(str(exc)))


def _render_groups(store, courses):
    groups, invitations = store.groups()
    st.caption(translate("接受邀請後，群組成員可查看大家都有空的時段。"))
    if invitations:
        st.subheader(translate("待回覆邀請"))
        st.caption(translate("接受後會將你的課表與行程納入這個群組的空檔計算。"))
        for invite in invitations:
            name, accept, decline = st.columns([3, 1, 1], vertical_alignment="center")
            name.text(invite["name"])
            if accept.button(translate("接受"), key=f"calendar_accept_{invite['id']}"):
                store.respond(invite["id"], True)
                st.session_state["calendar_group"] = invite["id"]
                st.rerun()
            if decline.button(translate("婉拒"), key=f"calendar_decline_{invite['id']}"):
                store.respond(invite["id"], False)
                st.rerun()

    with st.popover(translate("建立群組"), icon=":material/group_add:"):
        with st.form("calendar_create_group"):
            name = st.text_input(translate("群組名稱"), max_chars=60)
            submitted = st.form_submit_button(translate("建立群組"), type="primary")
        if submitted:
            if not name.strip():
                st.error(translate("請輸入群組名稱。"))
            else:
                st.session_state["calendar_group_next"] = store.create_group(name.strip())
                st.rerun()
    if not groups:
        st.info(translate("建立群組並邀請好友，就能查看共同空檔。"))
        return

    by_id = {group["id"]: group for group in groups}
    next_group = st.session_state.pop("calendar_group_next", None)
    if next_group in by_id:
        st.session_state["calendar_group"] = next_group
    group_id = st.selectbox(translate("選擇群組"), list(by_id), key="calendar_group", format_func=lambda value: by_id[value]["name"])
    if by_id[group_id]["owner_id"] == store.actor_id:
        available = store.invite_options(group_id)
        if available:
            with st.popover(translate("邀請好友")):
                with st.form(f"calendar_invite_{group_id}"):
                    selected = st.multiselect(translate("邀請好友"), list(available), format_func=available.__getitem__)
                    submitted = st.form_submit_button(translate("送出邀請"))
                if submitted:
                    store.invite(group_id, selected)
                    st.rerun()

    week = _pick_week("group_week")
    full_day = st.checkbox(translate("顯示全天時段"))
    start, end = (0, 1440) if full_day else (480, 1320)
    days, members, pending = store.availability(group_id, week, courses, start, end)
    st.caption(translate("已加入成員：{0}", ", ".join(members.values())))
    if pending:
        st.caption(translate("{0} 份邀請等待對方確認", pending))
    if len(members) < 2:
        st.info(translate("至少兩位成員加入後才會顯示共同空檔。"))
        return
    if not any(days.values()):
        st.info(translate("這週顯示的時段沒有共同空檔。"))
    st.caption(translate("共同空檔依已登錄的課程與行程計算。"))
    _weekly_grid(days, start, end, availability=True)
