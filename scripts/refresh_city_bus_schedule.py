"""從 TDX 下載經過「清華大學」站的市區公車與公路客運時刻表，存成 data/city_bus_schedule.json。

時刻表幾個月才改一次，所以打包進專案：伺服器沒有 TDX 金鑰或連不上時，
仍然能算出下一班幾點、末班是否已走、坐到哪一站要多久。

用法：python scripts/refresh_city_bus_schedule.py
"""

import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.api.tdx import get_token  # noqa: E402

BASE = "https://tdx.transportdata.tw/api/basic/v2/Bus/Schedule"
OUT = Path(__file__).resolve().parent.parent / "data" / "city_bus_schedule.json"
STOP = "清華大學"
# 要記錄抵達時間的站：火車站、高鐵、轉乘綠線去巨城的東門市場
KEY_STOPS = ["火車站", "新竹火車站(中正路)", "高鐵新竹站", "東門市場"]
ROUTES = ["182", "2", "31", "藍線1區", "先導公車"]
# 公路客運在 TDX 是另一個端點；5608 往市區的終點「中正路」離火車站走路幾分鐘
INTERCITY_ROUTES = ["5608"]
INTERCITY_KEY_STOPS = ["中正路"]
# 去巨城要轉乘的路線：從東門市場坐到巨城購物中心
TRANSFER = {"route": "綠線", "from": "東門市場", "to": "巨城購物中心"}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def fetch(routes, token, area="City/Hsinchu"):
    conditions = " or ".join(f"RouteName/Zh_tw eq '{route}'" for route in routes)
    # TDX 免費額度每秒只能查幾次，被擋（429）就等一下再試
    for attempt in range(5):
        response = requests.get(f"{BASE}/{area}", headers={"authorization": f"Bearer {token}"},
                                params={"$filter": f"({conditions})", "$format": "JSON"}, timeout=30)
        if response.status_code != 429:
            response.raise_for_status()
            return response.json()
        time.sleep(15 * (attempt + 1))
    response.raise_for_status()


def days_of(trip):
    service = trip.get("ServiceDay") or {}
    return "".join("1" if service.get(day) else "0" for day in DAYS)


def trips_through(schedule, first, wanted):
    """每一班車經過 first 的時間，以及之後各個 wanted 站的時間。"""
    trips = []
    for trip in schedule.get("Timetables") or []:
        stops = [(stop["StopName"]["Zh_tw"], stop.get("DepartureTime") or stop.get("ArrivalTime"))
                 for stop in sorted(trip["StopTimes"], key=lambda stop: stop["StopSequence"])]
        names = [name for name, _ in stops]
        if first not in names:
            continue
        index = names.index(first)
        later = {name: clock for name, clock in stops[index + 1:] if name in wanted and clock}
        trips.append({"days": days_of(trip), "at": stops[index][1], "stops": later})
    return sorted(trips, key=lambda trip: trip["at"])


def main():
    token = get_token()
    schedules = fetch(ROUTES + [TRANSFER["route"]], token)
    schedules_by_route = {}
    for schedule in schedules:
        route = schedule["RouteName"]["Zh_tw"]
        schedules_by_route.setdefault(route, []).append(schedule)

    routes = []
    for route, area, key_stops in ([(route, "City/Hsinchu", KEY_STOPS) for route in ROUTES]
                                   + [(route, "InterCity", INTERCITY_KEY_STOPS) for route in INTERCITY_ROUTES]):
        for schedule in fetch(route, token, area):
            trips = trips_through(schedule, STOP, key_stops)
            # 公路客運只留往火車站方向（有停 key_stops 的），反方向往竹東用不到
            if area == "InterCity":
                trips = [trip for trip in trips if trip["stops"]]
            if trips:
                routes.append({"route": route, "subroute": schedule["SubRouteName"]["Zh_tw"],
                               "direction": schedule["Direction"], "trips": trips})

    transfer = []
    for schedule in schedules_by_route.get(TRANSFER["route"], []):
        trips = trips_through(schedule, TRANSFER["from"], [TRANSFER["to"]])
        if any(TRANSFER["to"] in trip["stops"] for trip in trips):
            transfer.append({"subroute": schedule["SubRouteName"]["Zh_tw"], "direction": schedule["Direction"], "trips": trips})
    payload = {"_source": "TDX 運輸資料流通服務平臺（新竹市公車、公路客運時刻表）", "built_at": int(time.time()),
               "stop": STOP, "routes": routes, "transfer": {**TRANSFER, "schedules": transfer}}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(routes)} 條子路線、{sum(len(r['trips']) for r in routes)} 班 → {OUT}")


if __name__ == "__main__":
    main()
