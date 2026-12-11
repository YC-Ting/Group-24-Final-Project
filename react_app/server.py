"""Serve the React application and authorize access to the existing Supabase data."""

import base64
import json
import logging
import os
import re
import threading
import time
import tomllib
from hashlib import sha256
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx
from postgrest.exceptions import APIError
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from supabase import create_client

from services import achievements, ical, pokes, receipt_scan
from services.campus_map.campus_render import building_at, campus_scene, map_details
from services.campus_map.campus_route import walking_route
from services.campus_map.campus_places import load_places
from services.commute.campus_bus import (campus_arrivals, campus_bus_animation_routes, campus_bus_paths, campus_bus_stop_markers,
                                         campus_day_timetable, has_departures, is_expired, load_campus_bus, load_nanda, nanda_departures,
                                         now_tw, scheduled_campus_trips)
from services.commute.city_bus import city_board, city_guides, city_timetables, load_config
from services.commute.transport_view import search_places, transport_geometry
from services.commute.ubike import campus_bike_stations
from services.expense.expense_export import transfers_csv
from services.expense.expense_math import calculate_balances, minimize_transfers, parse_money
from services.expense.expense_store import ExpenseStore
from services.profile import campus_profiles, user_store
from services.profile.presence_status import infer_activity
from services.schedules import schedule
from services.schedules.calendar_model import RECURRENCES, class_blocks, event_blocks, week_start
from services.schedules.calendar_store import CalendarStore
from services.schedules.schedule_view import course_search_view, timetable_view, week_layout, week_window
from services.localization import activity_display, course_display


ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "react_app" / "dist"
DATA = ROOT / "data"
LANGUAGES = {"zh-TW", "en", "my", "id"}
LOG = logging.getLogger(__name__)


@lru_cache
def departments():
    return json.loads((DATA / "nthu_departments.json").read_text(encoding="utf-8"))


@lru_cache
def local_secrets():
    try:
        with (ROOT / ".streamlit" / "secrets.toml").open("rb") as file:
            return tomllib.load(file)
    except FileNotFoundError:
        return {}


@lru_cache
def frontend_secrets():
    path = ROOT / "react_app" / ".env.local"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    allowed = {"VITE_SUPABASE_URL", "VITE_SUPABASE_PUBLISHABLE_KEY"}
    values = {}
    for line in lines:
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or key not in allowed:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        else:
            value = value.split("#", 1)[0].strip()
        values[key] = value
    return values


def supabase_setting(name):
    value = os.environ.get(name) or local_secrets().get(name)
    if value:
        return value
    if name == "SUPABASE_SERVICE_ROLE_KEY":
        legacy = os.environ.get("SUPABASE_KEY") or local_secrets().get("SUPABASE_KEY")
        return legacy if isinstance(legacy, str) and legacy.startswith("sb_secret_") else None
    frontend_name = {
        "SUPABASE_URL": "VITE_SUPABASE_URL",
        "SUPABASE_PUBLISHABLE_KEY": "VITE_SUPABASE_PUBLISHABLE_KEY",
    }.get(name)
    if frontend_name:
        return os.environ.get(frontend_name) or frontend_secrets().get(frontend_name)
    return None


def credentials():
    url = supabase_setting("SUPABASE_URL")
    key = supabase_setting("SUPABASE_PUBLISHABLE_KEY")
    if not url or not isinstance(key, str) or not key.startswith("sb_publishable_") or key == supabase_setting("SUPABASE_SERVICE_ROLE_KEY"):
        raise HTTPException(503, "請設定 Supabase 網址與 publishable key。")
    return url, key


@lru_cache
def admin_client():
    url, _ = credentials()
    key = supabase_setting("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        raise HTTPException(503, "請設定 Supabase 伺服器金鑰。")
    return create_client(url, key)


@lru_cache
def auth_client():
    return create_client(*credentials())


class TTLCache:
    """很小的記憶體快取：每個請求都要驗證登入、讀個人檔案，各要一次往返 Supabase，
    快取幾十秒就能讓切換分頁、按按鈕明顯變快。"""

    def __init__(self, seconds, size=512):
        self.seconds, self.size = seconds, size
        self.items = {}
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            hit = self.items.get(key)
            if hit and hit[0] > time.monotonic():
                return hit[1]
            self.items.pop(key, None)
            return None

    def put(self, key, value):
        with self.lock:
            if len(self.items) >= self.size:
                self.items.pop(next(iter(self.items)))
            self.items[key] = (time.monotonic() + self.seconds, value)

    def drop(self, key):
        with self.lock:
            self.items.pop(key, None)


VERIFIED_TOKENS = TTLCache(120)
PROFILES = TTLCache(30)


def identity(request):
    prefix, _, token = request.headers.get("authorization", "").partition(" ")
    if prefix.lower() != "bearer" or not token:
        raise HTTPException(401, "請先登入。")
    digest = sha256(token.encode()).hexdigest()
    if (known := VERIFIED_TOKENS.get(digest)) is not None:
        return known
    try:
        user = auth_client().auth.get_user(token).user
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(401, "登入已失效。") from exc
    if not user or not user.email or not user.email_confirmed_at or not any(
        item.provider == "google" and (item.identity_data or {}).get("email_verified") is True
        and str((item.identity_data or {}).get("email", "")).casefold() == user.email.casefold()
        for item in user.identities or ()
    ):
        raise HTTPException(403, "請用已驗證電子郵件的 Google 帳號登入。")
    result = user.email.lower(), (user.user_metadata or {}).get("name", "")
    VERIFIED_TOKENS.put(digest, result)
    return result


def course_slots(body):
    """把前端送來的 {星期: [節次]} 檢查後整理好；空的星期不存。"""
    slots = {}
    for day, values in body.get("slots", {}).items():
        if day not in schedule.DAY_ORDER or not isinstance(values, list) or not set(values) <= set(schedule.PERIOD_ORDER):
            raise ValueError()
        if values:
            slots[day] = list(dict.fromkeys(values))
    return slots


def selected_courses(db, email):
    ids, custom = user_store.load(email, db)
    combined = {**schedule.load_courses(), **custom}
    return ids, custom, [combined[code] for code in ids if isinstance(code, str) and code in combined]


def own_profile(db, email, fresh=False):
    if not fresh and (cached := PROFILES.get(email)) is not None:
        return cached
    rows = db.table("profiles").select(campus_profiles.PROFILE_COLUMNS + ",preferred_language").eq("email", email).limit(2).execute().data
    if len(rows) > 1:
        raise HTTPException(409, "帳號資料重複，請聯絡管理員。")
    if rows:
        PROFILES.put(email, rows[0])
    return rows[0] if rows else None


def presence(db, email, profile, body):
    profile_id = profile["id"]
    if not body.get("online"):
        db.table("presence").delete().eq("user_id", profile_id).execute()
        return
    lat, lon = float(body["lat"]), float(body["lon"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError()
    activity = str(body.get("activity", ""))[:30]
    if body.get("mode") == "auto":
        _, _, courses = selected_courses(db, email)
        index = building_at(lon, lat)
        building = campus_scene()["buildings"]["features"][index]["properties"].get("name") if index is not None else None
        activity = infer_activity(lat, lon, float(body.get("accuracy", 0)), courses, load_places(),
                                  datetime.now(timezone.utc), building=building)
    db.table("presence").upsert({"user_id": profile_id, "lat": lat, "lon": lon, "activity": activity or "在線",
                                 "updated_at": datetime.now(timezone.utc).isoformat()}, on_conflict="user_id").execute()
    return check_in(db, profile_id, lat, lon, body.get("accuracy"))


def check_in(db, profile_id, lat, lon, accuracy):
    """校園探索打卡。打卡失敗（例如還沒套用 migration）不影響位置分享。"""
    try:
        accuracy = float(accuracy) if accuracy is not None else None
        return achievements.record_visit(db, profile_id, lat, lon, accuracy, now_tw().date())
    except (APIError, ValueError, TypeError):
        LOG.warning("Building check-in skipped")
        return None


def collected_pokes(db, profile_id):
    try:
        return pokes.collect(db, profile_id)
    except APIError:
        return []


def visited_buildings(db, profile_id):
    try:
        return sorted({row["building"] for row in achievements.visits(db, profile_id)})
    except APIError:
        return []


def seconds_since(timestamp, now):
    """Supabase 回傳的 ISO 時間距今幾秒；讀不懂時當作剛剛更新。"""
    try:
        moment = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
    except ValueError:
        return 0
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0, int((now - moment).total_seconds()))


def map_people(db, profile_id):
    friends, _, _ = campus_profiles.friend_connections(db, profile_id)
    ids = friends | {profile_id}
    # App 關掉後瀏覽器就不能再回報位置，所以保留最後一次的位置，並附上距今多久；
    # 直到本人再次開啟分享（更新位置）或關閉分享（刪除這筆）為止。
    rows = db.table("presence").select("user_id,lat,lon,activity,updated_at").in_("user_id", sorted(ids)).execute().data
    profiles = campus_profiles.profiles_by_id(db, ids, True)
    now = datetime.now(timezone.utc)
    return [{"id": row["user_id"], "lat": row["lat"], "lon": row["lon"], "activity": row["activity"],
             "age": seconds_since(row.get("updated_at"), now),
             "building": building_at(row["lon"], row["lat"]),
             "is_me": row["user_id"] == profile_id, "name": profiles[row["user_id"]]["name"],
             "avatar": campus_profiles.safe_avatar(profiles[row["user_id"]].get("avatar"))}
            for row in rows if row["user_id"] in profiles and row["lat"] is not None and row["lon"] is not None]


def event_fields(body):
    start, end = int(body["start_minute"]), int(body["end_minute"])
    recurrence, first = body["recurrence"], date.fromisoformat(body["event_date"])
    title = body["title"].strip()
    until = date.fromisoformat(body["repeat_until"]) if body.get("repeat_until") and recurrence != "once" else None
    if not (0 <= start < 1440 and start < end <= start + 1440 and end < 2880 and recurrence in RECURRENCES
            and 1 <= len(title) <= 80 and (until is None or until >= first)):
        raise ValueError()
    return {"title": title, "event_date": first.isoformat(), "start_minute": start, "end_minute": end,
            "recurrence": recurrence, "repeat_until": until.isoformat() if until else None}


def public_base(request):
    """給行事曆訂閱用的後端網址。部署在反向代理後面時，以 PUBLIC_API_URL 或 X-Forwarded-* 為準。"""
    configured = os.environ.get("PUBLIC_API_URL", "").strip().rstrip("/")
    if configured:
        return configured
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme}://{host}"


def feed_links(request, token):
    if not token:
        return {"url": None}
    url = f"{public_base(request)}/calendar/{token}.ics"
    webcal = re.sub(r"^https?://", "webcal://", url)
    return {"url": url, "webcal": webcal, "google": "https://calendar.google.com/calendar/r?cid=" + quote(webcal, safe="")}


def localized_courses(courses, language):
    if language not in {"en", "my", "id"}:
        return courses
    return [course_display(course, language) for course in courses]


def timetable_ics(db, email, calendar, language):
    courses = localized_courses(selected_courses(db, email)[2], language)
    return ical.calendar(courses, calendar.all_events(), now_tw().date())


def handle(request, body):
    action = request.path_params["action"]
    params = request.query_params
    if action == "config" and request.method == "GET":
        url, key = credentials()
        return {"url": url, "key": key}
    email, name = identity(request)
    db = admin_client()
    profile = own_profile(db, email)
    if action == "profile":
        if request.method == "GET":
            suggestion = None if profile else campus_profiles.suggest_friend_code(db, email)
            return {"profile": profile, "name": name, "suggested_code": suggestion}
        language = body["preferred_language"]
        if language not in LANGUAGES or body["department"] not in departments() and body["department"] != (profile or {}).get("department"):
            raise ValueError()
        fields = campus_profiles.profile_fields(body["name"], body["department"], body["friend_code"])
        fields.update(preferred_language=language, share_schedule=body.get("share_schedule") is True)
        if campus_profiles.friend_code_taken(db, fields["friend_code"], (profile or {}).get("id")):
            raise ValueError("這個好友 ID 已經有人使用，請換一個。")
        if body.get("avatar") is not None:
            raw = body["avatar"]
            if not isinstance(raw, str) or len(raw) > 6_700_000:
                raise ValueError()
            fields["avatar"] = campus_profiles.avatar_from_upload(base64.b64decode(raw, validate=True)) if raw else None
        if profile:
            db.table("profiles").update(fields).eq("id", profile["id"]).execute()
        else:
            db.table("profiles").insert({**fields, "email": email}).execute()
        return own_profile(db, email, fresh=True)
    if profile is None:
        raise HTTPException(403, "請先建立個人檔案。")
    pid = profile["id"]
    calendar = CalendarStore(db, pid)
    expenses = ExpenseStore(db, pid)
    if action == "calendar-feed" and request.method == "GET":
        return feed_links(request, calendar.feed_token(create=False))
    if action == "calendar-feed-reset" and request.method == "POST":
        return feed_links(request, calendar.reset_feed_token())
    if request.method == "GET":
        return read_action(action, params, db, email, pid, calendar, expenses)
    return write_action(action, body, db, email, profile, calendar, expenses)


def read_action(action, params, db, email, pid, calendar, expenses):
    now = now_tw()
    language = params.get("lang", "zh-TW")

    def localized(courses):
        if courses is None or language not in {"en", "my", "id"}:
            return courses
        return [course_display(course, language) for course in courses]

    if action == "map":
        bus = load_campus_bus()
        people = [{**person, "activity": activity_display(person["activity"], language)} for person in map_people(db, pid)]
        return {"people": people, "visited": visited_buildings(db, pid), "pokes": collected_pokes(db, pid), "bikes": [station for station in campus_bike_stations() if station["lng"] >= 120.981],
                "bus_trips": scheduled_campus_trips(now, bus, campus_bus_paths(), horizon_seconds=120),
                "server_time_ms": int(now.timestamp() * 1000), "bus_stops": campus_bus_stop_markers(bus)}
    if action == "friends":
        friends, incoming, outgoing = campus_profiles.friend_connections(db, pid)
        people = campus_profiles.profiles_by_id(db, friends | incoming, True)
        return {"friends": [people[key] for key in friends if key in people],
                "incoming": [people[key] for key in incoming if key in people], "outgoing": len(outgoing)}
    if action == "friend-schedule":
        courses = localized(campus_profiles.friend_schedule(db, pid, params["id"], schedule_db=db))
        return timetable_view(courses) if params.get("layout") == "1" else courses
    if action == "schedule":
        courses = localized(selected_courses(db, email)[2])
        return timetable_view(courses) if params.get("layout") == "1" else courses
    if action == "courses":
        term = params.get("q", "").strip()
        catalogue = schedule.load_courses()
        if language in {"en", "my", "id"}:
            catalogue = {code: course_display(course, language) for code, course in catalogue.items()}
        courses = schedule.search_courses(catalogue, term)[:100]
        return course_search_view(courses) if params.get("layout") == "1" else courses
    if action in {"agenda", "availability"}:
        week = week_start(date.fromisoformat(params.get("week", now.date().isoformat())))
        if action == "availability":
            free, names, pending = calendar.availability(params["id"], week, schedule.load_courses(), 0, 1440)
            return {"days": {day.isoformat(): [asdict(block) for block in blocks] for day, blocks in free.items()},
                    "members": names, "pending": pending, "invitees": calendar.invite_options(params["id"]),
                    "layout": week_layout(free, 480, 1320, availability=True),
                    "full_layout": week_layout(free, 0, 1440, availability=True)}
        events = calendar.events(week)
        courses = localized(selected_courses(db, email)[2])
        courses = [{**course, "course_classroom": course.get("display_classroom", course.get("course_classroom", ""))}
                   for course in courses]
        dates = [week + timedelta(days=n) for n in range(7)]
        days = {day: [*class_blocks(day, courses, lambda course: course.get("display_name", course["course_name"]),
                                   merge_consecutive=True), *event_blocks(day, events)] for day in dates}
        return {"days": {day.isoformat(): [asdict(block) for block in blocks] for day, blocks in days.items()},
                "layout": week_layout(days, *week_window(days)), "events": events}
    if action == "groups":
        joined, pending = calendar.groups()
        # 前端用 is_owner 決定顯示「刪除群組」還是「退出群組」
        return [[{**group, "is_owner": group["owner_id"] == pid} for group in joined], pending]
    if action == "activities":
        return expenses.activities()
    if action == "exploration":
        return achievements.summary(achievements.visits(db, pid))
    if action == "calendar-export":
        return {"ics": timetable_ics(db, email, calendar, language), "filename": "nthu-timetable.ics"}
    if action == "ledger":
        activity, memberships, entries = expenses.ledger(params["id"])
        entries = [{**entry, "editable": entry["created_by"] == pid} for entry in entries]
        guests = expenses.guests(params["id"])
        ids = {activity["owner_id"]} | {row["profile_id"] for row in memberships if row["status"] == "accepted"}
        # 已標記完成的轉帳也算進餘額，所以剩下的建議轉帳只會是還沒完成的
        balances = calculate_balances(ids | guests.keys(), entries)
        settlement = minimize_transfers(balances)
        completed = [{"id": entry["id"], "sender": entry["payer_id"], "recipient": next(iter(entry["weights"])),
                      "cents": entry["amount_cents"], "entry": entry} for entry in entries if entry.get("kind") == "transfer"]
        invites = expenses.invited_friends(params["id"])
        people = {**expenses.profiles(ids), **{key: {"id": key, "name": name, "guest": True} for key, name in guests.items()}}
        settlement_data = asdict(settlement)
        export = {"csv": transfers_csv(settlement_data["transfers"], people, params.get("lang"))} if "lang" in params else {}
        return {"activity": activity, "is_owner": activity["owner_id"] == pid, "people": people, "members": memberships,
                "entries": [entry for entry in entries if entry.get("kind") != "transfer"], "completed": completed,
                "settlement": settlement_data, "balances": balances, "invitees": invites,
                "receipt_ai": receipt_scan.ai_enabled(), **export}
    if action == "route":
        # App 內步行導航：在校園道路上找路線，不跳到外部地圖
        origin = (float(params["from_lon"]), float(params["from_lat"]))
        destination = (float(params["to_lon"]), float(params["to_lat"]))
        if not all(-180 <= lon <= 180 and -90 <= lat <= 90 for lon, lat in (origin, destination)):
            raise ValueError()
        return walking_route(origin, destination)
    if action == "transport":
        bus, shuttle, city = load_campus_bus(), load_nanda(), load_config()
        return {"bikes": campus_bike_stations(wait_seconds=2),
                "campus": {stop: [{**row, "time": row["time"].strftime("%H:%M")} for row in campus_arrivals(stop, now, bus, limit=8)]
                           for stop in bus["stops"]},
                "shuttle": {direction: [{**row, "time": row["time"].strftime("%H:%M")} for row in nanda_departures(direction, now, shuttle)]
                            for direction in shuttle["directions"]},
                # 時刻表視窗：校園公車各發車站今天的完整班表
                "campus_timetable": {stop: campus_day_timetable(stop, now, bus) for stop in bus["stops"]
                                     if has_departures(stop, now, bus)},
                "expired": is_expired(now, bus) or is_expired(now, shuttle),
                # 對外公車：即時到站，沒有就用時刻表補下一班；附上建議下車站與今天的班表
                "city": city_board(city, now), "city_guides": city_guides(city, now),
                "city_timetables": city_timetables(city, now)}
    raise HTTPException(404)


def write_action(action, body, db, email, profile, calendar, expenses):
    pid = profile["id"]
    if action == "presence":
        return {"ok": True, "checked_in": presence(db, email, profile, body)}
    elif action == "receipt-scan":
        codes = body.get("codes") or []
        image = body.get("image")
        if not isinstance(codes, list) or len(codes) > 10 or (image is not None and not isinstance(image, str)):
            raise ValueError()
        image_bytes = base64.b64decode(image, validate=True) if image else None
        return receipt_scan.scan([str(code)[:4000] for code in codes], image_bytes, now_tw().date())
    elif action == "friend-request":
        campus_profiles.send_friend_request(db, pid, body["code"])
    elif action == "poke":
        try:
            pokes.send(db, pid, str(body["id"]))
        except APIError as exc:
            # 資料庫還沒建立 pokes 表（migration 20261210_pokes.sql）時給看得懂的說明
            LOG.warning("Poke failed: %s", getattr(exc, "code", ""))
            raise ValueError("打招呼功能暫時無法使用，請稍後再試。") from exc
    elif action == "friend-accept":
        campus_profiles.accept_friend_request(db, pid, body["id"])
    elif action in {"course-add", "course-remove", "course-custom"}:
        ids, custom, _ = selected_courses(db, email)
        if action == "course-custom":
            code = f"custom-{uuid4().hex}"
            title = body["title"].strip()
            credits = float(body.get("credits", 0))
            if not 1 <= len(title) <= 100 or not 0 <= credits <= 30:
                raise ValueError()
            slots = course_slots(body)
            custom[code] = {"course_id": code, "course_name": title, "course_english_name": "",
                            "course_classroom": body.get("room", "")[:100], "course_teacher_name": body.get("teacher", "")[:100],
                            "course_credits": credits, "course_time": slots}
        else:
            code = body["id"]
        if action == "course-remove":
            ids = [item for item in ids if item != code]
            custom.pop(code, None)
        elif code not in ids and (code in schedule.load_courses() or code in custom):
            ids.append(code)
        user_store.save(email, ids, custom, db)
    elif action == "course-import":
        # 先預覽（dry_run）找到哪些課，使用者確認後再一次加入
        text = str(body.get("text", ""))[:20000]
        catalogue = schedule.load_courses()
        found, unknown = schedule.extract_course_ids(text, catalogue)
        ids, custom, _ = selected_courses(db, email)
        new = [code for code in found if code not in ids][:40]
        if not body.get("dry_run") and new:
            user_store.save(email, ids + new, custom, db)
        language = profile.get("preferred_language")
        courses = localized_courses([catalogue[code] for code in found], language)
        return {"courses": [{"course_id": course["course_id"], "name": course.get("display_name", course["course_name"]),
                             "teacher": course.get("display_teacher", course.get("course_teacher_name", "")),
                             "added": course["course_id"] in ids} for course in courses],
                "new": len(new), "unknown": unknown[:20]}
    elif action == "course-time":
        # 學校資料沒有公布時間的課（例如大一體育）：自己填上課時間，只存在自己的課表
        ids, custom, _ = selected_courses(db, email)
        code = body["id"]
        official = schedule.load_courses().get(code)
        if code not in ids or official is None:
            raise ValueError()
        room = str(body.get("room", "")).strip()[:100]
        custom[code] = {**official, "course_time": course_slots(body),
                        "course_classroom": room or official.get("course_classroom", ""), "time_set_by_user": True}
        user_store.save(email, ids, custom, db)
    elif action == "event-add":
        calendar.add_event(event_fields(body))
    elif action == "event-update":
        calendar.update_event(body["id"], event_fields(body))
    elif action == "event-remove":
        calendar.delete_event(body["id"])
    elif action == "group-create":
        name = body["name"].strip()
        if not 1 <= len(name) <= 60:
            raise ValueError()
        return {"id": calendar.create_group(name)}
    elif action == "group-rename":
        calendar.rename(body["id"], body["name"])
    elif action == "group-remove-member":
        calendar.remove_member(body["id"], body["member"])
    elif action == "activity-rename":
        expenses.rename(body["id"], body["name"])
    elif action == "activity-remove-member":
        expenses.remove_member(body["id"], body["member"])
    elif action == "group-delete":
        calendar.delete_group(body["id"])
    elif action == "activity-delete":
        expenses.delete_activity(body["id"])
    elif action == "group-respond":
        calendar.respond(body["id"], body["accept"] is True)
    elif action == "group-invite":
        calendar.invite(body["id"], body["ids"])
    elif action == "activity-create":
        return {"id": expenses.create_activity(body["name"])}
    elif action == "activity-respond":
        expenses.respond(body["id"], body["accept"] is True)
    elif action == "activity-invite":
        expenses.invite(body["id"], body["ids"])
    elif action == "activity-guest":
        expenses.add_guest(body["id"], str(body["name"]))
    elif action == "activity-archive":
        expenses.set_archived(body["id"], body["archived"] is True)
    elif action == "expense-transfer":
        cents = int(body["cents"])
        expenses.record_transfer(body["id"], body["sender"], body["recipient"], cents, now_tw().date())
    elif action in {"expense-save", "expense-void"}:
        activity_id = body["id"]
        previous = body.get("previous")
        if action == "expense-save":
            expenses.save_entry(activity_id, body["title"], body["payer_id"], parse_money(body["amount"]),
                                body["weights"], date.fromisoformat(body["date"]), body.get("note", ""), previous)
        elif isinstance(previous, dict):
            expenses.void_entry(activity_id, previous)
        else:
            raise ValueError()
    else:
        raise HTTPException(404)
    return {"ok": True}


STALE_CONNECTION = (httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError, httpx.ConnectError)


def user_message(exc):
    """程式自己寫的中文錯誤訊息直接告訴使用者；其他內部錯誤（例如型別轉換）只回一般說明。"""
    message = str(exc.args[0]) if exc.args and isinstance(exc.args[0], str) else ""
    return message if re.search(r"[\u4e00-\u9fff]", message) else "請確認欄位內容或伺服器設定。"


async def api(request):
    try:
        if request.method == "POST":
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > 7_000_000:
                    raise HTTPException(413, "資料太大。")
            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ValueError()
        else:
            body = {}
        try:
            result = await run_in_threadpool(handle, request, body)
        except STALE_CONNECTION:
            # 閒置太久後，和 Supabase 之間保留的連線可能已被對方關閉，請求根本沒送到；重試一次就會換新連線。
            LOG.info("Retrying after a stale Supabase connection")
            result = await run_in_threadpool(handle, request, body)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    except HTTPException as exc:
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return JSONResponse({"error": user_message(exc)}, status_code=400)
    except APIError as exc:
        LOG.warning("Supabase operation failed: %s", exc.code)
        return JSONResponse({"error": "資料暫時無法讀取或儲存。"}, status_code=503)
    except Exception:
        LOG.exception("NTHU Friends request failed")
        return JSONResponse({"error": "服務暫時無法使用。"}, status_code=503)


@lru_cache(maxsize=1)
def map_module_source():
    definitions = {
        "CAMPUS_MAP_DATA": campus_scene(),
        "BUS_ROUTES": campus_bus_animation_routes(load_campus_bus(), campus_bus_paths()),
        "NTHU_EMBLEM_URL": "/app/static/nthu-emblem.jpg",
    }
    source = "\n".join(f"const {key} = {json.dumps(value, ensure_ascii=False, separators=(',', ':'))};"
                       for key, value in definitions.items())
    return source + "\n" + (ROOT / "services/campus_map/campus_map.js").read_text(encoding="utf-8")


def map_module(request):
    return Response(map_module_source(), media_type="application/javascript")


@lru_cache(maxsize=2)
def details_json(compact):
    return json.dumps(map_details(compact), ensure_ascii=False, separators=(",", ":"))


def campus_map_details(request):
    return Response(details_json(request.query_params.get("compact") == "1"), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=300"})


def calendar_feed(request):
    """手機行事曆訂閱的網址（不需登入，靠網址裡的祕密代碼辨識是誰）。"""
    try:
        db = admin_client()
        profile_id = CalendarStore.profile_for_token(db, request.path_params["token"])
        if profile_id is None:
            return PlainTextResponse("Not found", status_code=404)
        rows = db.table("profiles").select("email,preferred_language").eq("id", profile_id).limit(1).execute().data
        if not rows or not rows[0].get("email"):
            return PlainTextResponse("Not found", status_code=404)
        text = timetable_ics(db, rows[0]["email"], CalendarStore(db, profile_id), rows[0].get("preferred_language"))
    except STALE_CONNECTION + (APIError, HTTPException):
        return PlainTextResponse("Temporarily unavailable", status_code=503, headers={"Retry-After": "300"})
    return Response(text, media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "private, max-age=300",
                             "Content-Disposition": 'inline; filename="nthu-timetable.ics"'})


async def calendar_feed_async(request):
    return await run_in_threadpool(calendar_feed, request)


@lru_cache(maxsize=2)
def public_json(name):
    data = transport_geometry() if name == "transport" else search_places()
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def transport_map(request):
    return Response(public_json("transport"), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=3600"})


def campus_search(request):
    return Response(public_json("search"), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=3600"})


def index(request):
    if not (DIST / "index.html").is_file():
        return Response("Build the React frontend before starting the production server.", status_code=503)
    return FileResponse(DIST / "index.html")


def service_worker(request):
    return FileResponse(DIST / "sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


# 前端部署在其他網域（例如 Cloudflare Pages）時，在 ALLOWED_ORIGINS 填入該網址，多個以逗號分隔。
ALLOWED_ORIGINS = [origin.strip().rstrip("/") for origin in os.environ.get("ALLOWED_ORIGINS", "").split(",") if origin.strip()]

app = Starlette(middleware=[
    Middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
               allow_headers=["Authorization", "Content-Type"], max_age=86400),
], routes=[
    # 給排程 ping 使用，讓 Render 免費方案的服務保持喚醒。
    Route("/healthz", lambda _: PlainTextResponse("ok", headers={"Cache-Control": "no-store"})),
    Route("/api/{action}", api, methods=["GET", "POST"],
          middleware=[Middleware(GZipMiddleware, minimum_size=1200, compresslevel=5)]),
    Route("/calendar/{token}.ics", calendar_feed_async),
    Route("/transport-map.json", transport_map,
          middleware=[Middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)]),
    Route("/campus-search.json", campus_search,
          middleware=[Middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)]),
    Route("/campus-map.mjs", map_module, middleware=[Middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)]),
    Route("/campus-map-details.json", campus_map_details,
          middleware=[Middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)]),
    Mount("/app/static", app=StaticFiles(directory=ROOT / "static")),
    Mount("/assets", app=StaticFiles(directory=DIST / "assets", check_dir=False)),
    Mount("/pwa", app=StaticFiles(directory=DIST / "pwa", check_dir=False)),
    Route("/manifest.webmanifest", lambda _: FileResponse(
        DIST / "manifest.webmanifest", media_type="application/manifest+json")),
    Route("/sw.js", service_worker),
    Route("/", index),
])
