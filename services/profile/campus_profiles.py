"""Profile editing and access to mutually confirmed friends."""

import base64
import re
import secrets
import unicodedata
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from postgrest.exceptions import APIError

from services.schedules import schedule
from services.profile import user_store


PROFILE_COLUMNS = "id,name,friend_code,department,avatar,share_schedule"
AVATAR_PREFIX = "data:image/jpeg;base64,"


def normalize_friend_id(value):
    """朋友輸入的 ID：去掉空白、全形數字轉半形。舊帳號自訂的英數 ID 仍然有效，所以不限定六位數字。"""
    value = re.sub(r"\s", "", unicodedata.normalize("NFKC", value))
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", value):
        raise ValueError("找不到這個好友 ID。")
    return value.upper()


def friend_code_taken(db, code):
    return bool(db.table("profiles").select("id").eq("friend_code", code).execute().data)


def new_friend_code(db, attempts=20):
    """系統配發的好友 ID：六位數字，第一位不是 0，唸出來、輸入時都不會漏字。"""
    for _ in range(attempts):
        code = str(secrets.randbelow(900_000) + 100_000)
        if not friend_code_taken(db, code):
            return code
    raise RuntimeError("No free friend ID was found.")


def create_profile(db, fields, attempts=3):
    """建立個人檔案並配發好友 ID；兩個人同時抽到同一組時，資料庫會擋下，再抽一次。"""
    for attempt in range(attempts):
        try:
            db.table("profiles").insert({**fields, "friend_code": new_friend_code(db)}).execute()
            return
        except APIError as error:
            if error.code != "23505" or "friend_code" not in str(error.message) or attempt == attempts - 1:
                raise


def profile_fields(name, department):
    name, department = name.strip(), department.strip()
    if not 1 <= len(name) <= 20 or not 1 <= len(department) <= 40:
        raise ValueError("請填寫暱稱（最多 20 字）與系所（最多 40 字）。")
    return {"name": name, "department": department}


def avatar_from_upload(content):
    if len(content) > 5_000_000:
        raise ValueError("請上傳 5 MB 以下的照片。")
    try:
        with Image.open(BytesIO(content), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError("照片解析度太高，請縮小後再上傳。")
            thumbnail = ImageOps.fit(ImageOps.exif_transpose(image), (96, 96)).convert("RGB")
            output = BytesIO()
            thumbnail.save(output, format="JPEG", quality=74, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("無法讀取這張照片，請使用 JPG、PNG 或 WebP。") from exc
    return AVATAR_PREFIX + base64.b64encode(output.getvalue()).decode("ascii")


def safe_avatar(value):
    if isinstance(value, str) and len(value) <= 30_000 and value.startswith(AVATAR_PREFIX):
        if re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", value[len(AVATAR_PREFIX):]):
            return value
    return ""


def friend_connections(db, user_id):
    outgoing_rows = db.table("friendships").select("friend_id").eq("user_id", user_id).execute().data
    incoming_rows = db.table("friendships").select("user_id").eq("friend_id", user_id).execute().data
    outgoing = {row["friend_id"] for row in outgoing_rows} - {user_id}
    incoming = {row["user_id"] for row in incoming_rows} - {user_id}
    return outgoing & incoming, incoming - outgoing, outgoing - incoming


def profiles_by_id(db, ids, profile_ready):
    if not ids:
        return {}
    fields = PROFILE_COLUMNS if profile_ready else "id,name,friend_code"
    rows = db.table("profiles").select(fields).in_("id", list(ids)).execute().data
    return {row["id"]: row for row in rows}


def send_friend_request(db, user_id, raw_id):
    friend_id = normalize_friend_id(raw_id)
    # LIKE treats underscores as wildcards. Escape them for an exact ILIKE lookup.
    rows = (db.table("profiles").select("id,friend_code")
            .ilike("friend_code", friend_id.replace("_", r"\_")).execute().data)
    other = next((row for row in rows if row["friend_code"].upper() == friend_id), None)
    if other is None:
        raise ValueError("找不到這個好友 ID。")
    other_id = other["id"]
    if other_id == user_id:
        raise ValueError("無法加入自己的好友 ID。")
    db.table("friendships").upsert({"user_id": user_id, "friend_id": other_id},
                                  on_conflict="user_id,friend_id").execute()


def accept_friend_request(db, user_id, other_id):
    _, incoming, _ = friend_connections(db, user_id)
    if other_id not in incoming:
        raise ValueError("這個好友邀請已不存在。")
    db.table("friendships").upsert({"user_id": user_id, "friend_id": other_id},
                                  on_conflict="user_id,friend_id").execute()


def friend_schedule(db, user_id, friend_id, *, schedule_db=None):
    confirmed, _, _ = friend_connections(db, user_id)
    if friend_id not in confirmed:
        return None
    rows = (db.table("profiles").select("email,share_schedule")
            .eq("id", friend_id).execute().data)
    if not rows or not rows[0]["share_schedule"]:
        return None
    selected, custom = user_store.load(rows[0]["email"], schedule_db if schedule_db is not None else db)
    courses = {**schedule.load_courses(), **custom}
    return [courses[code] for code in selected if code in courses]
