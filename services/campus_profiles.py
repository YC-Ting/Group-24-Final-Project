"""Profile editing and access to mutually confirmed friends."""

import base64
import re
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from services import schedule, user_store


PROFILE_COLUMNS = "id,name,friend_code,department,avatar,share_schedule"
AVATAR_PREFIX = "data:image/jpeg;base64,"


# 新的好友 ID 只能用英文字母與數字；舊規則允許底線，已存在的舊 ID 仍可沿用與被搜尋。
FRIEND_ID_PATTERN = r"[A-Za-z0-9]{3,20}"
LEGACY_FRIEND_ID_PATTERN = r"[A-Za-z0-9_]{3,20}"


def normalize_friend_id(value, *, allow_legacy=False):
    value = value.strip()
    pattern = LEGACY_FRIEND_ID_PATTERN if allow_legacy else FRIEND_ID_PATTERN
    if not re.fullmatch(pattern, value):
        raise ValueError("好友 ID 需為 3 到 20 個英文字母或數字。")
    return value.upper()


def profile_with_friend_id(db, friend_id):
    """Return the profile holding this friend ID, or None when nobody uses it."""
    # LIKE treats underscores as wildcards. Escape them so codes saved under the
    # older rule still match exactly.
    rows = (db.table("profiles").select("id,friend_code")
            .ilike("friend_code", friend_id.replace("_", r"\_")).execute().data)
    return next((row for row in rows if row["friend_code"].upper() == friend_id), None)


def ensure_friend_id_available(db, friend_id, *, owner_id=None):
    """Reject a friend ID that another profile already holds."""
    other = profile_with_friend_id(db, friend_id)
    if other is not None and other["id"] != owner_id:
        raise ValueError("這個好友 ID 已被使用。")


def profile_fields(name, department, friend_id, current_id=None):
    name, department = name.strip(), department.strip()
    if not 1 <= len(name) <= 20 or not 1 <= len(department) <= 40:
        raise ValueError("請填寫暱稱（最多 20 字）與系所（最多 40 字）。")
    # 沿用自己原本含底線的舊 ID 可以照常存檔；改成別的 ID 時才套用新規則。
    keeps_current = bool(current_id) and friend_id.strip().upper() == current_id.upper()
    return {"name": name, "department": department,
            "friend_code": normalize_friend_id(friend_id, allow_legacy=keeps_current)}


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
    # 其他人可能還在用舊規則建立、含底線的 ID，查詢時要能找到他們。
    friend_id = normalize_friend_id(raw_id, allow_legacy=True)
    other = profile_with_friend_id(db, friend_id)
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
