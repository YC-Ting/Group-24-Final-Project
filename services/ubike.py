import requests

API_URL = "https://apis.youbike.com.tw/json/station-yb2.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0 Safari/537.36",
}


def get_nthu_stations():
    """抓取清大校園內的 YouBike 站點即時資訊。失敗時回傳空 list。"""
    try:
        r = requests.get(API_URL, headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    return [
        {
            "station_no": s["station_no"],
            "name": s["name_tw"],
            "can_rent": s["available_spaces"],
            "can_return": s["empty_spaces"],
            "total": s["parking_spaces"],
            "lat": float(s["lat"]),
            "lng": float(s["lng"]),
            "updated_at": s["updated_at"],
        }
        for s in data
        if s["district_tw"] == "東區" and s["name_tw"].startswith("清華大學")
    ]