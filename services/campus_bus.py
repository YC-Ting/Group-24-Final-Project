import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).parent.parent
CAMPUS_FILE = BASE_DIR / "data" / "campus_bus.json"
NANDA_FILE = BASE_DIR / "data" / "nanda_shuttle.json"

TAIPEI = ZoneInfo("Asia/Taipei")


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
        print(f"讀取 {path.name} 失敗：{e}")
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


def nearest_stop(lat, lng, data):
    """離使用者最近的站，回傳 (站名, 距離公尺)；沒有可用座標回 None。"""
    best = None
    for name, pos in data["stops"].items():
        if pos["lat"] == 0 and pos["lng"] == 0:
            continue
        d = _distance_m(lat, lng, pos["lat"], pos["lng"])
        if best is None or d < best[1]:
            best = (name, d)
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

    回傳 [{"route", "line", "time", "wait"}]。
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
                results.append({
                    "route": line or "校園公車",
                    "line": line,
                    "time": depart,
                    "wait": int((depart - now).total_seconds() // 60),
                })

    results.sort(key=lambda r: r["time"])
    return results[:limit]


def campus_status(now, data):
    """今天的狀態說明，正常營運回空字串。"""
    exc = _exception_for(now, data)
    if exc is not None:
        return exc["reason"]
    kind = day_kind(now)
    if kind == "sunday":
        return "今天是週日，校園公車停駛。"
    if kind == "saturday":
        return "今天是週六，全天僅四班。"
    return ""


# ---------- 南大區間車（點對點）----------

def _parse_minute(raw):
    """'55F' -> (55, {'fri_off': True, 'paid': False})"""
    flags = {"fri_off": raw.endswith("F"), "paid": raw.endswith("P")}
    return int(raw.rstrip("FP")), flags


def nanda_departures(direction, now, data, limit=3):
    """某個方向接下來的區間車。回傳 [{"route", "time", "wait", "paid"}]。"""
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
                    results.append({
                        "route": route_name,
                        "time": depart,
                        "wait": int((depart - now).total_seconds() // 60),
                        "paid": flags["paid"],
                    })

    results.sort(key=lambda r: r["time"])
    return results[:limit]


def nanda_status(now, data):
    exc = _exception_for(now, data)
    if exc is not None:
        return exc["reason"]
    return ""