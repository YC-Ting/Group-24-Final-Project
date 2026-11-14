import json
from pathlib import Path

import requests

from services.ubike import _credentials   # 共用 TDX 金鑰讀取

TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/TDXConnect"
    "/protocol/openid-connect/token"
)
BASE_URL = "https://tdx.transportdata.tw/api/basic"

BASE_DIR = Path(__file__).parent.parent
CONFIG_FILE = BASE_DIR / "data" / "city_bus.json"

# TDX 的站牌狀態代碼
STOP_STATUS = {
    0: None,            # 正常，看 EstimateTime
    1: "尚未發車",
    2: "交管不停靠",
    3: "末班車已過",
    4: "今日未營運",
}


def load_config():
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"讀取 city_bus.json 失敗：{e}")
        return None


def _get_token():
    client_id, client_secret = _credentials()
    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
        timeout=15,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def _format_wait(item):
    """把一筆到站資料轉成人看得懂的字串。

    EstimateTime 是「還有幾秒到」，但只有 StopStatus 為 0 時才有，
    沒車的時候那個欄位整個不存在，所以必須用 get()。

    回傳 (顯示文字, 分鐘數或 None)
    """
    status = STOP_STATUS.get(item.get("StopStatus"))
    if status is not None:
        return status, None

    seconds = item.get("EstimateTime")
    if seconds is None:
        return "無班次資訊", None

    minutes = seconds // 60
    if minutes < 1:
        return "即將進站", 0
    return f"{minutes} 分鐘後", minutes


def get_arrivals(config):
    """查清大站各目的地的公車到站狀況。

    回傳 {目的地: [{"route", "text", "minutes", "plate", "is_last"}]}
    失敗時回傳空 dict。
    """
    try:
        token = _get_token()
    except Exception as e:
        print("TDX 認證失敗：", e)
        return {}

    headers = {"authorization": f"Bearer {token}"}
    city = config["city"]
    stop_name = config["stop_name"]

    # route -> {direction: 目的地}
    # 同一條路線可能同時服務兩個目的地（例如 182 兩個方向），
    # 整理成這個結構才能一次查完、再分派到正確的目的地。
    wanted = {}
    for dest, entries in config["destinations"].items():
        for e in entries:
            wanted.setdefault(e["route"], {})[e["direction"]] = dest

    results = {dest: [] for dest in config["destinations"]}

    # 一次把所有路線查完。分開查會在短時間內連打多次 API，
    # 觸發 TDX 的頻率限制（429）。
    conditions = " or ".join(f"RouteName/Zh_tw eq '{r}'" for r in wanted)
    try:
        r = requests.get(
            f"{BASE_URL}/v2/Bus/EstimatedTimeOfArrival/City/{city}",
            headers=headers,
            params={
                "$filter": f"StopName/Zh_tw eq '{stop_name}' and ({conditions})",
                "$format": "JSON",
            },
            timeout=20,
        )
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print("查詢公車動態失敗：", e)
        return {}

    for item in data:
        route = item["RouteName"]["Zh_tw"]
        dest = wanted.get(route, {}).get(item.get("Direction"))
        if dest is None:
            continue

        text, minutes = _format_wait(item)
        plate = item.get("PlateNumb")
        results[dest].append({
            "route": route,
            "text": text,
            "minutes": minutes,
            "plate": plate if plate and plate != "-1" else None,
            "is_last": item.get("IsLastBus", False),
        })

    # 同一條路線可能有多個子路線（SubRoute），各自回報一筆。
    # 對使用者而言只關心「這條線幾分鐘後來」，所以每條路線只留最快的。
    for dest in results:
        best = {}
        for b in results[dest]:
            prev = best.get(b["route"])
            if prev is None:
                best[b["route"]] = b
                continue
            if prev["minutes"] is None and b["minutes"] is not None:
                best[b["route"]] = b
            elif (prev["minutes"] is not None and b["minutes"] is not None
                  and b["minutes"] < prev["minutes"]):
                best[b["route"]] = b

        merged = list(best.values())
        merged.sort(key=lambda x: (x["minutes"] is None, x["minutes"] or 0))
        results[dest] = merged

    return results