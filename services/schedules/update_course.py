import json
import time

from pathlib import Path
from tempfile import NamedTemporaryFile

import requests
import urllib3

BASE_DIR = Path(__file__).resolve().parents[2]
COURSE_FILE = BASE_DIR / "data" / "courses.json"
REQUEST_DATA = BASE_DIR / "data" / "request_data.json"
COURSE_DATA_PATH = "https://www.ccxp.nthu.edu.tw/ccxp/INQUIRE/JH/OPENDATA/open_course_data.json"

CHECK_INTERVAL = 86400   # 正常情況：一天檢查一次
RETRY_INTERVAL = 3600    # 失敗時：一小時後再試
TIMEOUT = 15             # 秒，避免網站沒回應時整個頁面卡住
REQUIRED_FIELDS = {"科號", "課程中文名稱", "課程英文名稱", "學分數", "停開註記", "教室與上課時間", "授課教師"}

# 學校網站的憑證驗證會失敗，所以 verify=False（原本的做法），這裡只是關掉警告訊息
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def _read_state():
    try:
        with open(REQUEST_DATA, encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    if not isinstance(state.get("Update_course"), dict):
        state["Update_course"] = {}
    info = state.setdefault("Update_course", {})
    if not isinstance(info.get("last_request_time"), (int, float)):
        info["last_request_time"] = 0
    if not isinstance(info.get("Last-Modified"), str):
        info["Last-Modified"] = ""
    return state


def _replace_json(data):
    """Keep readers on the previous complete version until a new one is ready."""
    temporary = None
    path = REQUEST_DATA
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            json.dump(data, file, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_state(state):
    _replace_json(state)


def _validated_courses(content):
    records = json.loads(content)
    if not isinstance(records, list) or not records:
        raise ValueError("Empty or invalid course catalogue")
    for course in records:
        if not isinstance(course, dict) or not REQUIRED_FIELDS <= course.keys():
            raise ValueError("Incomplete course record")
        if not all(isinstance(course[key], str) for key in REQUIRED_FIELDS - {"學分數"}):
            raise ValueError("Invalid course fields")
        if not course["科號"].strip() or not isinstance(course["學分數"], (str, int, float)):
            raise ValueError("Invalid course code or credits")
    return records


def update():
    """課程資料有更新並寫入成功時回傳 True，其他情況（不需要更新、失敗）回傳 False"""
    state = _read_state()
    info = state["Update_course"]
    now = int(time.time())

    # 還沒到檢查時間，直接跳過（不用連網）
    if COURSE_FILE.exists() and now - info["last_request_time"] < CHECK_INTERVAL:
        return False

    try:
        headers = {}
        if COURSE_FILE.exists() and info["Last-Modified"]:
            headers["If-Modified-Since"] = info["Last-Modified"]
        resp = requests.get(COURSE_DATA_PATH, headers=headers, verify=False, timeout=TIMEOUT)
        resp.raise_for_status()
        last_modified = resp.headers.get("Last-Modified", "")
        unchanged = resp.status_code == 304 or bool(last_modified and last_modified == info["Last-Modified"])
        if unchanged and COURSE_FILE.exists():
            info["last_request_time"] = now
            _write_state(state)
            return False
        records = _validated_courses(resp.content)
        _replace_json(COURSE_FILE, records)
    except (requests.RequestException, OSError, ValueError):
        # 連不上或內容不對：沿用現有的 courses.json，一小時後再試
        info["last_request_time"] = now - CHECK_INTERVAL + RETRY_INTERVAL
        _write_state(state)
        return False

    info["last_request_time"] = now
    info["Last-Modified"] = last_modified
    _write_state(state)
    return True


if __name__ == "__main__":
    # React 版改為手動或排程執行：python -m services.schedules.update_course
    print("課程資料已更新" if update() else "課程資料沒有變更")
