"""校園探索：分享位置時走進有名字的建築就算打卡，累積經驗值與徽章。

每棟建築每天最多記一次（building_visits 的主鍵是 帳號 + 建築 + 日期），
經驗值和徽章都從這些紀錄算出來，不另外存，規則改了也不必搬資料。
"""

from collections import Counter
from functools import lru_cache

from services.campus_map.campus_render import building_at, campus_scene

GENERIC_NAME = "校園建築"
# 定位誤差太大時，可能其實在隔壁棟，不算打卡
MAX_ACCURACY_METERS = 60
NEW_BUILDING_XP = 50
REVISIT_XP = 10
BADGE_XP = 100
SPORTS = {"新體育館", "校友體育館", "游泳池", "室內網球場", "桌球館"}
LIBRARY = "總圖書館"

# (代碼, 名稱, 說明, 目標值, 進度計算)
BADGES = (
    ("first-step", "第一步", "第一次在建築打卡", 1, lambda s: s["buildings"]),
    ("explorer", "校園探險家", "去過 10 棟不同的建築", 10, lambda s: s["buildings"]),
    ("pathfinder", "清華活地圖", "去過 30 棟不同的建築", 30, lambda s: s["buildings"]),
    ("dorm-hopper", "宿舍巡禮", "去過 5 棟宿舍（齋）", 5, lambda s: s["dorms"]),
    ("athlete", "運動健將", "去過 3 個運動場館", 3, lambda s: s["sports"]),
    ("bookworm", "圖書館常客", "在 10 個不同的日子去總圖書館", 10, lambda s: s["library_days"]),
    ("daily-life", "清華日常", "累積 30 天有打卡", 30, lambda s: s["days"]),
)


@lru_cache(maxsize=1)
def named_buildings():
    """地圖上有專屬名稱的建築（同名的多個區塊算同一棟）。"""
    names = {feature["properties"].get("name") for feature in campus_scene()["buildings"]["features"]}
    return sorted(name for name in names if name and name != GENERIC_NAME)


def building_name(lon, lat):
    index = building_at(lon, lat)
    if index is None:
        return None
    name = campus_scene()["buildings"]["features"][index]["properties"].get("name")
    return name if name and name != GENERIC_NAME else None


def record_visit(db, profile_id, lat, lon, accuracy, today):
    """在有名字的建築裡就記一筆今天的造訪；同一天重複回報不會重複計分。

    回傳 None（不在有名字的建築裡）或 {"building": 名稱, "new": 今天是否第一次在這裡打卡}。
    """
    if accuracy is None or not 0 <= accuracy <= MAX_ACCURACY_METERS:
        return None
    name = building_name(lon, lat)
    if name is None:
        return None
    result = db.table("building_visits").upsert(
        {"profile_id": profile_id, "building": name, "visit_date": today.isoformat()},
        on_conflict="profile_id,building,visit_date", ignore_duplicates=True).execute()
    # ON CONFLICT DO NOTHING：只有真的新增時才會回傳資料列
    return {"building": name, "new": bool(result.data)}


def visits(db, profile_id):
    rows, offset = [], 0
    while True:
        page = (db.table("building_visits").select("building,visit_date").eq("profile_id", profile_id)
                .order("visit_date").range(offset, offset + 999).execute().data)
        rows.extend(page)
        if len(page) < 1000:
            return rows
        offset += len(page)


def level_for(xp):
    """第 n 級需要累積 50·n·(n-1) 經驗值：0、100、300、600…，越後面越慢。"""
    level = 1
    while xp >= 50 * (level + 1) * level:
        level += 1
    return level, 50 * level * (level - 1), 50 * (level + 1) * level


def summary(rows):
    known = set(named_buildings())
    rows = [row for row in rows if row["building"] in known]
    per_building = Counter(row["building"] for row in rows)
    first_seen = {}
    for row in rows:
        first_seen.setdefault(row["building"], row["visit_date"])
    stats = {
        "buildings": len(per_building),
        "dorms": sum(1 for name in per_building if "齋" in name),
        "sports": len(SPORTS & per_building.keys()),
        "library_days": per_building.get(LIBRARY, 0),
        "days": len({row["visit_date"] for row in rows}),
    }
    badges = []
    for key, name, description, goal, progress in BADGES:
        value = progress(stats)
        badges.append({"id": key, "name": name, "description": description, "goal": goal,
                       "progress": min(value, goal), "earned": value >= goal})
    xp = (NEW_BUILDING_XP * len(per_building) + REVISIT_XP * (len(rows) - len(per_building))
          + BADGE_XP * sum(badge["earned"] for badge in badges))
    level, floor, ceiling = level_for(xp)
    return {
        "xp": xp, "level": level, "level_floor": floor, "next_level": ceiling,
        "visited": sorted(per_building, key=lambda name: first_seen[name], reverse=True),
        "visit_counts": dict(per_building), "total_buildings": len(known), "badges": badges,
        "rules": {"new": NEW_BUILDING_XP, "revisit": REVISIT_XP, "badge": BADGE_XP},
    }
