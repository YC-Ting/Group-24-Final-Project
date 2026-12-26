"""市區公車時刻表：下一班幾點、末班是否已走、今天的班表、坐到目的地要多久。

資料來自 data/city_bus_schedule.json（scripts/refresh_city_bus_schedule.py 從 TDX 下載）。
即時到站資料抓不到時（例如還沒發車、伺服器沒有 TDX 金鑰），就用這份時刻表補上。
"""

import json
from functools import lru_cache
from pathlib import Path
from statistics import median

SCHEDULE_FILE = Path(__file__).resolve().parents[2] / "data" / "city_bus_schedule.json"


@lru_cache(maxsize=2)
def _load(version):
    del version
    try:
        return json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"routes": [], "transfer": {}}


def load_schedule():
    try:
        return _load(SCHEDULE_FILE.stat().st_mtime_ns)
    except OSError:
        return {"routes": [], "transfer": {}}


def minute_of(clock):
    hour, minute = map(int, clock.split(":"))
    return hour * 60 + minute


def clock_of(minute):
    minute %= 1440
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _runs_today(trip, now):
    days = trip.get("days") or "1111111"
    return days[now.weekday()] == "1"


def _trips(route, direction, data):
    return [trip for item in data.get("routes", [])
            if item["route"] == route and item["direction"] == direction for trip in item["trips"]]


def todays_times(route, direction, now, data=None):
    """今天這條路線、這個方向經過清華大學站的所有時間（已排序、去除重複）。"""
    data = data or load_schedule()
    return sorted({trip["at"] for trip in _trips(route, direction, data) if _runs_today(trip, now)}, key=minute_of)


def next_departure(route, direction, now, data=None):
    """下一班經過清華大學站的時間與還要等幾分鐘；今天已經沒有車就回傳 None。"""
    current = now.hour * 60 + now.minute
    for clock in todays_times(route, direction, now, data):
        if minute_of(clock) >= current:
            return {"time": clock, "minutes": minute_of(clock) - current}
    return None


def ride_minutes(trips, start_key, stop):
    """從起點坐到 stop 一般要幾分鐘（各班次的中位數）；start_key 是起點時間欄位。"""
    durations = [(minute_of(trip["stops"][stop]) - minute_of(trip[start_key])) % 1440
                 for trip in trips if stop in trip.get("stops", {})]
    return round(median(durations)) if durations else None


def route_guide(route, direction, candidates, data=None):
    """建議在哪一站下車：candidates 依序找第一個這條路線會停的站，並附上大約坐多久。"""
    data = data or load_schedule()
    trips = _trips(route, direction, data)
    for stop in candidates:
        minutes = ride_minutes(trips, "at", stop)
        if minutes is not None:
            return {"route": route, "direction": direction, "alight": stop, "minutes": minutes}
    return None


def transfer_guide(now, data=None):
    """去巨城的轉乘段：從東門市場坐綠線到巨城購物中心要多久，以及今天接下來的幾班。"""
    data = data or load_schedule()
    transfer = data.get("transfer") or {}
    trips = [trip for schedule in transfer.get("schedules", []) for trip in schedule["trips"]
             if transfer.get("to") in trip.get("stops", {})]
    if not trips:
        return None
    current = now.hour * 60 + now.minute
    upcoming = sorted({trip["at"] for trip in trips if _runs_today(trip, now) and minute_of(trip["at"]) >= current},
                      key=minute_of)
    return {"route": transfer["route"], "from": transfer["from"], "to": transfer["to"],
            "minutes": ride_minutes(trips, "at", transfer["to"]), "next": upcoming[:3]}
