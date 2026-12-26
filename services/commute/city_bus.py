import json
import requests

from pathlib import Path

from services.api.tdx import get_token
from services.commute.city_bus_schedule import load_schedule, next_departure, route_guide, todays_times, transfer_guide

BASE_URL = "https://tdx.transportdata.tw/api/basic"

BASE_DIR = Path(__file__).resolve().parents[2]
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
        #print(f"讀取 city_bus.json 失敗：{e}")
        return None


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
        token = get_token()
    except Exception as e:
        # print("TDX 認證失敗：", e)
        return {}

    headers = {"authorization": f"Bearer {token}"}
    city = config["city"]
    stop_name = config["stop_name"]

    # route -> {direction: [目的地]}
    # 同一條路線可能服務好幾個目的地（例如 182 兩個方向；往市區的 182 也是去巨城的第一段），
    # 整理成這個結構才能一次查完、再分派到正確的目的地。
    wanted = {}
    for dest, entries in config["destinations"].items():
        for e in entries:
            wanted.setdefault(e["route"], {}).setdefault(e["direction"], []).append(dest)

    results = {dest: [] for dest in config["destinations"]}

    # 市區公車與公路客運（例如 5608）在 TDX 是不同的端點，各查一次；
    # 同一種的路線合併成一次查完，分開查會在短時間內連打多次 API，觸發 TDX 的頻率限制（429）。
    intercity = {e["route"] for entries in config["destinations"].values() for e in entries if e.get("intercity")}
    data = []
    succeeded = False
    for path, routes in ((f"City/{city}", [r for r in wanted if r not in intercity]),
                         ("InterCity", [r for r in wanted if r in intercity])):
        if not routes:
            continue
        conditions = " or ".join(f"RouteName/Zh_tw eq '{r}'" for r in routes)
        try:
            r = requests.get(
                f"{BASE_URL}/v2/Bus/EstimatedTimeOfArrival/{path}",
                headers=headers,
                params={
                    "$filter": f"StopName/Zh_tw eq '{stop_name}' and ({conditions})",
                    "$format": "JSON",
                },
                timeout=20,
            )
            r.raise_for_status()
            data.extend(r.json())
            succeeded = True
        except Exception as e:
            # 其中一種查不到時，另一種照常顯示；缺的由時刻表補上
            # print("查詢公車動態失敗：", e)
            continue
    if not succeeded:
        return {}

    # print(data)
    for item in data:
        route = item["RouteName"]["Zh_tw"]
        text, minutes = _format_wait(item)
        plate = item.get("PlateNumb")
        for dest in wanted.get(route, {}).get(item.get("Direction"), []):
            results[dest].append({
                "route": route,
                "text": text,
                "minutes": minutes,
                "plate": plate if plate and plate != "-1" else None,
                "is_last": item.get("IsLastBus", False),
                "status": item.get("StopStatus"),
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

# 這些狀態代表今天不會停或不營運，不用時刻表補「下一班」
NO_SERVICE = {2, 4}


def city_board(config, now, arrivals=None, data=None):
    """每個目的地、每條路線的狀態：有即時到站就用即時；沒有就用時刻表補上下一班或「末班已走」。

    伺服器沒有 TDX 金鑰或連不上時 arrivals 是空的，整張表都由時刻表算出來。
    """
    data = data or load_schedule()
    live = get_arrivals(config) if arrivals is None else arrivals
    board = {}
    for dest, entries in config["destinations"].items():
        rows = {row["route"]: row for row in live.get(dest, [])}
        merged = []
        for entry in entries:
            row = dict(rows.get(entry["route"]) or {"route": entry["route"], "text": "", "minutes": None,
                                                   "plate": None, "is_last": False, "status": None})
            row["direction"] = entry["direction"]
            if row["minutes"] is None and row.get("status") not in NO_SERVICE:
                upcoming = next_departure(entry["route"], entry["direction"], now, data)
                if upcoming:
                    row["next_time"], row["next_minutes"] = upcoming["time"], upcoming["minutes"]
                elif row.get("status") == 3 or todays_times(entry["route"], entry["direction"], now, data):
                    row["last_gone"] = True
                elif not row["text"]:
                    row["text"] = "今日未營運"
            merged.append(row)
        # 即時到站的排前面，再來是時刻表的下一班，最後是末班已走、今日未營運
        merged.sort(key=lambda row: (0, row["minutes"]) if row["minutes"] is not None
                    else (1, row["next_minutes"]) if "next_minutes" in row else (2, 0))
        board[dest] = merged
    return board


def city_guides(config, now, data=None):
    """各目的地建議在哪一站下車、大約坐多久；去巨城另外附上轉乘綠線的資訊。"""
    data = data or load_schedule()
    guides = {}
    for dest, guide in config.get("guides", {}).items():
        routes = [found for entry in config["destinations"].get(dest, [])
                  if (found := route_guide(entry["route"], entry["direction"], guide["alight"], data))]
        guides[dest] = {"routes": routes, "note": guide.get("note", ""),
                        "transfer": transfer_guide(now, data) if guide.get("transfer") else None}
    return guides


def city_timetables(config, now, data=None):
    """今天各路線經過清華大學站的完整班表。"""
    data = data or load_schedule()
    return {dest: [{"route": entry["route"], "direction": entry["direction"],
                    "times": todays_times(entry["route"], entry["direction"], now, data)} for entry in entries]
            for dest, entries in config["destinations"].items()}
