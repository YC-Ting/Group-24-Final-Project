"""好友之間「打招呼」：對方下次開著 App 時（地圖每 15 秒更新）會跳出提示。"""

from datetime import datetime, timedelta, timezone

from services.profile.campus_profiles import friend_connections

COOLDOWN = timedelta(seconds=60)
KEEP = timedelta(days=1)


def send(db, sender, recipient, now=None):
    now = now or datetime.now(timezone.utc)
    friends, _, _ = friend_connections(db, sender)
    if recipient not in friends:
        raise ValueError("只能和已確認的好友打招呼。")
    recent = (db.table("pokes").select("id").eq("from_id", sender).eq("to_id", recipient)
              .gte("created_at", (now - COOLDOWN).isoformat()).limit(1).execute().data)
    if recent:
        raise ValueError("剛剛已經打過招呼了，稍等一下再試。")
    db.table("pokes").insert({"from_id": sender, "to_id": recipient}).execute()


def collect(db, recipient, now=None):
    """取出還沒看過的招呼並標記為已讀；超過一天的就不再提示。"""
    now = now or datetime.now(timezone.utc)
    rows = (db.table("pokes").select("id,from_id,created_at").eq("to_id", recipient).is_("seen_at", "null")
            .gte("created_at", (now - KEEP).isoformat()).order("created_at").limit(20).execute().data)
    if not rows:
        return []
    db.table("pokes").update({"seen_at": now.isoformat()}).in_("id", [row["id"] for row in rows]).execute()
    senders = sorted({row["from_id"] for row in rows})
    names = {row["id"]: row for row in db.table("profiles").select("id,name,avatar").in_("id", senders).execute().data}
    # 同一個人連續打了好幾次，只提示一次
    latest = {}
    for row in rows:
        latest[row["from_id"]] = row
    return [{"id": row["id"], "from": key, "name": names.get(key, {}).get("name", ""), "at": row["created_at"]}
            for key, row in latest.items() if key in names]
