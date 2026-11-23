import json
import time

from pathlib import Path

import requests
import urllib3

BASE_DIR = Path(__file__).parent.parent
COURSE_FILE = BASE_DIR / "data" / "courses.json"
REQUEST_DATA = BASE_DIR / "data" / "request_data.json"
COURSE_DATA_PATH = "https://www.ccxp.nthu.edu.tw/ccxp/INQUIRE/JH/OPENDATA/open_course_data.json"

CHECK_INTERVAL = 86400   # 正常情況：一天檢查一次
RETRY_INTERVAL = 3600    # 失敗時：一小時後再試
TIMEOUT = 15             # 秒，避免網站沒回應時整個頁面卡住

# 學校網站的憑證驗證會失敗，所以 verify=False（原本的做法），這裡只是關掉警告訊息
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def _read_state():
    try:
        with open(REQUEST_DATA, encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    info = state.setdefault("Update_course", {})
    info.setdefault("last_request_time", 0)
    info.setdefault("Last-Modified", "")
    return state


def _write_state(state):
    with open(REQUEST_DATA, "w", encoding="utf-8") as f:
        json.dump(state, f)


def update():
    """課程資料有更新並寫入成功時回傳 True，其他情況（不需要更新、失敗）回傳 False"""
    state = _read_state()
    info = state["Update_course"]
    now = int(time.time())

    # 還沒到檢查時間，直接跳過（不用連網）
    if now - info["last_request_time"] < CHECK_INTERVAL:
        return False

    try:
        resp = requests.get(COURSE_DATA_PATH, verify=False, timeout=TIMEOUT)
        resp.raise_for_status()
        text = resp.content.decode("utf-8-sig") # what do you mean by checking whether "open_course_data.JSON" is a json file?
    except Exception:
        # 連不上或內容不對：沿用現有的 courses.json，一小時後再試
        info["last_request_time"] = now - CHECK_INTERVAL + RETRY_INTERVAL
        _write_state(state)
        return False

    last_modified = resp.headers.get("Last-Modified", "")
    info["last_request_time"] = now

    unchanged = last_modified and last_modified == info["Last-Modified"]
    if unchanged and COURSE_FILE.exists():
        _write_state(state)  # 沒有新資料，但記錄這次檢查的時間
        return False

    # 先寫到暫存檔再換掉，避免別人讀到寫到一半的檔案
    tmp = COURSE_FILE.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(COURSE_FILE)

    info["Last-Modified"] = last_modified
    _write_state(state)
    return True


if __name__ == "__main__":
    # 舊版由 Streamlit 課表頁觸發；React 版改為手動或排程執行：python -m services.update_course
    print("課程資料已更新" if update() else "課程資料沒有變更")
