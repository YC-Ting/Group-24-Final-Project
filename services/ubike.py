import tomllib
from pathlib import Path

import requests

TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/TDXConnect"
    "/protocol/openid-connect/token"
)
BASE_URL = "https://tdx.transportdata.tw/api/basic"
CITY = "Hsinchu"

# 清大校園四站的 StationUID。用站號而不是站名比對，
# 因為 TDX 的站名帶 "YouBike2.0_" 前綴，而且日後可能改寫法。
NTHU_UIDS = {
    "HSZ500401004",   # 小吃部
    "HSZ500401008",   # 北校門
    "HSZ500401016",   # 台達館
    "HSZ500401030",   # 南大校區
}

_SECRETS_FILE = Path(__file__).parent.parent / ".streamlit" / "secrets.toml"


def _credentials():
    """讀出 TDX 金鑰。

    優先用 Streamlit 的 st.secrets（雲端部署時金鑰放在平台後台，
    不是檔案裡），讀不到才退回本地檔案。
    """
    try:
        import streamlit as st
        return st.secrets["TDX_CLIENT_ID"], st.secrets["TDX_CLIENT_SECRET"]
    except Exception:
        pass
    data = tomllib.loads(_SECRETS_FILE.read_text(encoding="utf-8"))
    return data["TDX_CLIENT_ID"], data["TDX_CLIENT_SECRET"]


def _get_token():
    """用金鑰換一張 Access Token。

    TDX 是兩段式認證：金鑰換 token，之後請求帶 token。
    token 有效 24 小時，所以呼叫端應該快取，不要每次都換。
    """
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


def get_nthu_stations():
    """抓取清大校園內的 YouBike 站點即時資訊。失敗時回傳空 list。

    TDX 把靜態（站名、座標）和動態（可借可還）拆成兩個端點，
    用 StationUID 接起來。
    """
    try:
        token = _get_token()
        stations = _fetch(f"/v2/Bike/Station/City/{CITY}", token)
        availability = _fetch(f"/v2/Bike/Availability/City/{CITY}", token)
    except Exception as e:
        print("YouBike 抓取失敗：", e)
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