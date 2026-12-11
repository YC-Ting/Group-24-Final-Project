import json
import math
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parents[2]
CAMPUS_FILE = BASE_DIR / "data" / "campus_bus.json"
PATHS_FILE = BASE_DIR / "data" / "campus_bus_paths.json"
NANDA_FILE = BASE_DIR / "data" / "nanda_shuttle.json"

TAIPEI = ZoneInfo("Asia/Taipei")

__all__ = ['load_campus_bus', 'load_nanda', 'nearest_stop', 'now_tw', 'is_expired',
           'campus_arrivals', 'campus_status', 'has_departures',
           'nanda_departures', 'nanda_status',]

# 超過這個距離就當作不在校園內。
# 校園直徑約 1.5 公里，800 公尺足以涵蓋校內任一點到最近站牌。
NEAR_LIMIT_M = 800


def now_tw():
    """目前的台北時間。

    雲端伺服器通常跑在 UTC，直接用 datetime.now() 會差 8 小時，
    所以明確指定時區。
    """
    return datetime.now(TAIPEI)


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        # print(f"讀取 {path.name} 失敗：{e}")
        return None


def load_campus_bus():
    return _load(CAMPUS_FILE)


def load_nanda():
    return _load(NANDA_FILE)


# ---------- 共用 ----------

def day_kind(now):
    """0-4 週一到週五 / 5 週六 / 6 週日"""
    wd = now.weekday()
    if wd <= 4:
        return "weekday"
    if wd == 5:
        return "saturday"
    return "sunday"


def _exception_for(now, data):
    """今天有沒有特殊公告。有的話回傳那筆，沒有回 None。"""
    return data.get("exceptions", {}).get(now.strftime("%Y-%m-%d"))


def is_expired(now, data):
    """時刻表是否已過適用期間。

    過期之後資料就不可信了，但程式不會自己知道——
    所以要主動檢查並提醒，避免給出錯誤的班次。
    """
    try:
        return now.date() > date.fromisoformat(data["valid_to"])
    except Exception:
        return False


def format_wait(minutes):
    """把分鐘數轉成好讀的字串。152 -> '2 小時 32 分後'"""
    if minutes < 1:
        return "即將發車"
    if minutes < 60:
        return f"{minutes} 分鐘後"
    h, m = divmod(minutes, 60)
    return f"{h} 小時 {m} 分後" if m else f"{h} 小時後"


def _distance_m(lat1, lng1, lat2, lng2):
    """兩點間大概距離（公尺）。

    經緯度是球面上的角度，但在校園這種幾公里的尺度，
    當成平面算誤差小到看不出來。

    緯度每 1 度固定約 111 公里。
    經度每 1 度要再乘上 cos(緯度)——經線在赤道最寬、
    往兩極收攏成一點，所以緯度越高，同樣 1 度越短。
    """
    dlat = (lat2 - lat1) * 111_000
    dlng = (lng2 - lng1) * 111_000 * math.cos(math.radians(lat1))
    return math.hypot(dlat, dlng)


def nearest_stop(lat, lng, data, max_m=NEAR_LIMIT_M):
    """離使用者最近的站，回傳 (站名, 距離公尺)。

    超過 max_m 就回傳 None——「最近的站在 3 公里外」
    對使用者沒有意義，那表示人根本不在校園。
    """
    best = None
    for name, pos in data["stops"].items():
        if pos["lat"] == 0 and pos["lng"] == 0:
            continue
        d = _distance_m(lat, lng, pos["lat"], pos["lng"])
        if best is None or d < best[1]:
            best = (name, d)
    if best is None or best[1] > max_m:
        return None
    return best


# ---------- 校園公車 ----------

def _campus_table(now, data):
    """今天適用的發車表，以及限定路線（沒有限定就是 None）。"""
    exc = _exception_for(now, data)
    if exc is not None:
        return exc.get("departures", {}), exc.get("routes_only")
    kind = day_kind(now)
    if kind == "sunday":
        return {}, None
    return data["departures"].get(kind, {}), None


def _parse_campus_minute(raw):
    """'45R' -> (45, '紅線')；'45G' -> (45, '綠線')；
    '45B' -> (45, '紅線/綠線')；'45' -> (45, None)

    PDF 用文字顏色標示路線：紅色=紅線、綠色=綠線、
    黑色=紅綠線同時於台積館下山。轉成文字後顏色會遺失，
    所以在資料檔用 R/G/B 後綴記錄。

    週六班次的 PDF 沒有標示路線，所以是 None，顯示時用通用圖示。
    """
    if isinstance(raw, int):
        return raw, None
    text = str(raw).strip()
    suffix = {"R": "紅線", "G": "綠線", "B": "紅線/綠線"}
    if text and text[-1] in suffix:
        return int(text[:-1]), suffix[text[-1]]
    return int(text), None


def has_departures(stop_name, now, data):
    """這一站今天有沒有發車班次。"""
    table, _ = _campus_table(now, data)
    return stop_name in table


def campus_arrivals(stop_name, now, data, limit=3):
    """某一站接下來的校園公車發車時刻。

    只回傳「這一站實際發車」的班次。中途經過的到站時間需要準確的
    站間行車時間才算得出來，目前 sequence 的 offset 仍是估計值，
    推算結果不可靠，所以不顯示。

    回傳 [{"route", "line", "time", "wait", "wait_text"}]。
    """
    table, _ = _campus_table(now, data)

    hours = table.get(stop_name)
    if not hours:
        return []

    results = []
    for hour_str, minutes in hours.items():
        for raw in minutes:
            minute, line = _parse_campus_minute(raw)
            depart = now.replace(hour=int(hour_str), minute=minute,
                                 second=0, microsecond=0)
            if depart > now:
                wait = int((depart - now).total_seconds() // 60)
                results.append({
                    "route":  "校園公車",
                    "line": line,
                    "time": depart,
                    "wait": wait,
                    "wait_text": format_wait(wait),
                })

    results.sort(key=lambda r: r["time"])
    return results[:limit]


def campus_day_timetable(stop_name, now, data):
    """今天這一站的完整發車表（包含已經開走的班次），給「時刻表」視窗用。

    回傳 [{"time": "HH:MM", "line": "紅線" / "綠線" / "紅線/綠線" / None, "past": bool}]。
    """
    table, _ = _campus_table(now, data)
    rows = []
    for hour_str, minutes in (table.get(stop_name) or {}).items():
        for raw in minutes:
            minute, line = _parse_campus_minute(raw)
            depart = now.replace(hour=int(hour_str), minute=minute, second=0, microsecond=0)
            rows.append({"time": depart.strftime("%H:%M"), "line": line, "past": depart <= now})
    return sorted(rows, key=lambda row: row["time"])


def campus_status(now, data):
    """今天的狀態說明，正常營運回空字串。"""
    exc = _exception_for(now, data)
    if exc is not None:
        return exc["reason"]
    kind = day_kind(now)
    if kind == "sunday":
        return "今天是週日，校園公車停駛。"
    if kind == "saturday":
        return "今天是週六，全天僅四班（PDF 未標示路線）。"
    return ""


@lru_cache(maxsize=1)
def campus_bus_paths():
    return _load(PATHS_FILE) or {}


def campus_bus_stop_markers(data):
    if not data:
        return []
    overrides = data.get("route_stop_positions", {})
    main = [{"id": f"stop/{name}", "name": name,
             "line": "綠線" if name in overrides.get("紅線", {}) else None, **position}
            for name, position in data["stops"].items() if position["lat"] and position["lng"]]
    for line, stops in overrides.items():
        main.extend({"id": f"stop/{name}/{line}", "name": name, "line": line, **position}
                    for name, position in stops.items())
    return main


def _position_along_leg(points, fraction):
    lengths = [_distance_m(a[1], a[0], b[1], b[0]) for a, b in zip(points, points[1:])]
    remaining = max(0, min(1, fraction)) * sum(lengths)
    for i, length in enumerate(lengths):
        if remaining <= length or i == len(lengths) - 1:
            a, b = points[i:i + 2]
            ratio = min(1, remaining / length) if length else 0
            heading = math.degrees(math.atan2((b[0] - a[0]) * math.cos(math.radians(a[1])), b[1] - a[1]))
            return a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio, heading % 360
        remaining -= length
    return (*points[0], 0)


def campus_bus_route_plan(data, paths):
    if not data:
        return {}
    routes = {}
    for line, route in data["routes"].items():
        sequence = route["sequence"]
        if len(paths.get(line, [])) != len(sequence) - 1:
            continue
        routes[line] = [
            {"start": left["offset"] * 60, "end": right["offset"] * 60,
             "next_stop": right["stop"], "points": points}
            for left, right, points in zip(sequence, sequence[1:], paths[line])
        ]
    return routes


def campus_bus_animation_routes(data, paths):
    """Compile route distances and bearings once for the browser's animation clock."""
    routes = campus_bus_route_plan(data, paths)
    for legs in routes.values():
        for leg in legs:
            points = leg.pop("points")
            distance = 0.0
            segments = []
            for first, last in zip(points, points[1:]):
                east = (last[0] - first[0]) * 101_060
                north = (last[1] - first[1]) * 111_320
                length = math.hypot(east, north)
                if length:
                    segments.append({"a": first, "b": last, "length": length, "start": distance,
                                     "heading": math.degrees(math.atan2(east, north))})
                    distance += length
            leg.update(segments=segments, distance=distance)
    return routes


def scheduled_campus_trips(now, data, paths, horizon_seconds=0):
    """Return valid scheduled trips, with a look-ahead for in-browser animation."""
    if not data or not date.fromisoformat(data["valid_from"]) <= now.date() <= date.fromisoformat(data["valid_to"]):
        return []
    table, routes_only = _campus_table(now, data)
    trips = []
    # 台積館的時間是下山時刻，不另算一台車。未標示路線的班次也無法定位。
    for origin in ("北校門口", "綜二館"):
        for hour, entries in table.get(origin, {}).items():
            for entry in entries:
                minute, line = _parse_campus_minute(entry)
                if line not in paths or (routes_only and line not in routes_only):
                    continue
                departure = now.replace(hour=int(hour), minute=minute, second=0, microsecond=0)
                elapsed = (now - departure).total_seconds() / 60
                if elapsed * 60 < -horizon_seconds:
                    continue
                sequence = data["routes"][line]["sequence"]
                start = next((i for i, stop in enumerate(sequence) if stop["stop"] == origin), None)
                if start is None or len(paths[line]) != len(sequence) - 1:
                    continue
                start_seconds = sequence[start]["offset"] * 60
                if elapsed * 60 + start_seconds >= sequence[-1]["offset"] * 60:
                    continue
                trips.append({
                    "id": f"{line}-{origin}-{departure.isoformat()}", "line": line,
                    "origin": origin, "departure": departure.strftime("%H:%M"),
                    "departure_ms": int(departure.timestamp() * 1000), "start_seconds": start_seconds,
                })
    return trips


def estimate_campus_buses(now, data, paths):
    """Spread travel time along each road leg by distance, without implying GPS tracking."""
    routes = campus_bus_route_plan(data, paths)
    buses = []
    for trip in scheduled_campus_trips(now, data, paths):
        position = now.timestamp() - trip["departure_ms"] / 1000 + trip["start_seconds"]
        for leg in routes[trip["line"]]:
            if leg["start"] <= position < leg["end"]:
                fraction = (position - leg["start"]) / (leg["end"] - leg["start"])
                lng, lat, heading = _position_along_leg(leg["points"], fraction)
                buses.append({**trip, "lng": lng, "lat": lat, "heading": heading, "next_stop": leg["next_stop"]})
                break
    return buses


# ---------- 南大區間車（點對點）----------

def _parse_minute(raw):
    """'55F' -> (55, {'fri_off': True, 'paid': False})"""
    flags = {"fri_off": raw.endswith("F"), "paid": raw.endswith("P")}
    return int(raw.rstrip("FP")), flags


ROUTE_NUMBERS = {"一": "1", "二": "2", "三": "3", "四": "4"}


def nanda_route_label(route_name, paid=False):
    """時刻表的路線代號（例如「一台積館」）轉成看得懂的「1 號線・經台積館」。"""
    number = ROUTE_NUMBERS.get(route_name[:1])
    label = f"{number} 號線・經{route_name[1:]}" if number and len(route_name) > 1 else route_name
    return label + "（付費 83 號公車）" if paid else label


def nanda_departures(direction, now, data, limit=3):
    """某個方向接下來的區間車。

    回傳 [{"route", "time", "wait", "wait_text", "paid"}]。
    """
    exc = _exception_for(now, data)
    if exc is not None:
        table = exc.get(direction)
        if table is None:
            return []
    else:
        kind = day_kind(now)
        key = "weekday" if kind == "weekday" else "weekend"
        table = data["directions"][direction].get(key, {})

    is_friday = now.weekday() == 4
    results = []

    for hour_str, routes in table.items():
        for route_name, times in routes.items():
            for raw in times:
                minute, flags = _parse_minute(raw)
                if flags["fri_off"] and is_friday:
                    continue
                depart = now.replace(hour=int(hour_str), minute=minute,
                                     second=0, microsecond=0)
                if depart > now:
                    wait = int((depart - now).total_seconds() // 60)
                    results.append({
                        "route": route_name,
                        "line": nanda_route_label(route_name, flags["paid"]),
                        "time": depart,
                        "wait": wait,
                        "wait_text": format_wait(wait),
                        "paid": flags["paid"],
                    })

    results.sort(key=lambda r: r["time"])
    return results[:limit]


def nanda_status(now, data):
    exc = _exception_for(now, data)
    if exc is not None:
        return exc["reason"]
    return ""
