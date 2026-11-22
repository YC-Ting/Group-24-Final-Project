import requests
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Lock
from time import monotonic

from services.TDX_request import get_token

BASE_URL = "https://tdx.transportdata.tw/api/basic"
CITY = "Hsinchu"
YOUBIKE_FEED = "https://apis.youbike.com.tw/json/station-yb2.json"

# 清大校園四站的 StationUID。用站號而不是站名比對，
# 因為 TDX 的站名帶 "YouBike2.0_" 前綴，而且日後可能改寫法。
NTHU_UIDS = {
    "HSZ500401004",   # 小吃部
    "HSZ500401008",   # 北校門
    "HSZ500401016",   # 台達館
    "HSZ500401030",   # 南大校區
}
NTHU_STATIONS = (
    ("500401004", "清華大學(小吃部)", 24.79307, 120.99335, 50),
    ("500401008", "清華大學(北校門)", 24.79684, 120.99669, 80),
    ("500401016", "清華大學(台達館)", 24.79535, 120.99197, 40),
    ("500401030", "清華大學(南大校區)", 24.79429, 120.96453, 60),
)


def _fetch(path, token):
    r = requests.get(
        BASE_URL + path,
        headers={"authorization": f"Bearer {token}"},
        params={"$format": "JSON"},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()


def _clean_name(raw):
    """'YouBike2.0_清華大學(北校門)' -> '清華大學(北校門)'"""
    return raw.split("_", 1)[-1] if "_" in raw else raw


def _tdx_stations():
    """抓取清大校園內的 YouBike 站點即時資訊。失敗時回傳空 list。

    TDX 把靜態（站名、座標）和動態（可借可還）拆成兩個端點，
    用 StationUID 接起來。
    """
    try:
        token = get_token()
        stations = _fetch(f"/v2/Bike/Station/City/{CITY}", token)
        availability = _fetch(f"/v2/Bike/Availability/City/{CITY}", token)
    except Exception as e:
        # print("YouBike 抓取失敗：", e)
        return []

    # 先把即時資料整理成 UID -> 資料，方便查
    live = {a["StationUID"]: a for a in availability
            if a["StationUID"] in NTHU_UIDS}

    results = []
    for s in stations:
        uid = s["StationUID"]
        if uid not in NTHU_UIDS:
            continue
        a = live.get(uid)
        if a is None:
            continue
        pos = s["StationPosition"]
        results.append({
            "station_no": s["StationID"],
            "name": _clean_name(s["StationName"]["Zh_tw"]),
            "can_rent": a["AvailableRentBikes"],
            "can_return": a["AvailableReturnBikes"],
            "total": s["BikesCapacity"],
            "lat": pos["PositionLat"],
            "lng": pos["PositionLon"],
            "updated_at": a["UpdateTime"][:19].replace("T", " "),
            "electric": a.get("AvailableRentBikesDetail", {}).get("ElectricBikes"),
        })

    results.sort(key=lambda r: r["name"])
    return results


def get_nthu_stations():
    """Return live counts from the official YouBike feed, falling back to TDX."""
    try:
        response = requests.get(YOUBIKE_FEED, timeout=(3, 6))
        response.raise_for_status()
        station_numbers = {row[0] for row in NTHU_STATIONS}
        stations = [{
            "station_no": row["station_no"], "name": row["name_tw"],
            "lat": float(row["lat"]), "lng": float(row["lng"]),
            "can_rent": row["available_spaces"], "can_return": row["empty_spaces"],
            "electric": row.get("available_spaces_detail", {}).get("eyb"),
            "total": row["parking_spaces"], "updated_at": row["time"],
            "source": "YouBike",
        } for row in response.json()
            if row["station_no"] in station_numbers and row["status"] == 1]
        if stations:
            return stations
    except (requests.RequestException, ValueError, TypeError, KeyError):
        pass
    return [{**row, "source": "TDX"} for row in _tdx_stations()]


_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="campus-youbike")
_lock = Lock()
_pending = None
_live = {}
_expires = 0


def campus_bike_stations(wait_seconds=0):
    """Share one refresh between the map and commute page; keep station locations offline."""
    global _pending, _live, _expires
    with _lock:
        if _pending is None and monotonic() >= _expires:
            _pending = _pool.submit(get_nthu_stations)
        refresh = _pending
    if refresh is not None:
        try:
            rows = refresh.result(timeout=wait_seconds)
        except TimeoutError:
            rows = None
        except Exception:
            rows = []
        if rows is not None:
            with _lock:
                if _pending is refresh:
                    _live = {str(row["station_no"]): row for row in rows}
                    _expires = monotonic() + (60 if rows else 30)
                    _pending = None
    with _lock:
        live = _live if monotonic() < _expires + 120 else {}
    return [{
        "station_no": number, "name": name, "lat": lat, "lng": lng, "total": capacity,
        "can_rent": None, "can_return": None, "updated_at": None, **live.get(number, {}),
    } for number, name, lat, lng, capacity in NTHU_STATIONS]
