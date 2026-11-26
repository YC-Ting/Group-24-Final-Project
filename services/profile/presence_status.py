"""Infer a map activity only when schedule, time and GPS agree."""

from datetime import datetime, timedelta, timezone

from services.schedules.schedule import PERIOD_TIMES
from services.campus_map.campus_places import distance_m, nearby_place, normalize_name


TAIWAN_TIME = timezone(timedelta(hours=8))
DAY_NAMES = ("一", "二", "三", "四", "五", "六", "日")
DEFAULT_MATCH_RADIUS_M = 80

IN_CLASS = "正在上{0}課"
RESTING = "休息中"
STUDYING = "在偷卷"

# Course data often uses short building codes instead of the map's full name.
ROOM_ALIASES = {
    "genii": "第二綜合大樓",
    "綜二": "第二綜合大樓",
    "geniii": "第三綜合大樓",
    "綜三": "第三綜合大樓",
    "geni": "第一綜合大樓",
    "綜一": "第一綜合大樓",
    "tsmc": "台積館",
    "台積": "台積館",
    "delta台達": "台達館",
    "台達": "台達館",
    "lsii": "生命科學二館",
    "生二": "生命科學二館",
    "lsi": "生命科學一館",
    "生一": "生命科學一館",
    "coe教院": "教育館",
    "edu教": "教育館",
    "engi工一": "工程一館",
    "chem化": "化學館",
    "che化工": "化工館",
    "phys物": "物理館",
    "alumgym校友pe館": "校友體育館",
    "ltm綠能": "綠色低碳能源大樓",
    "炯朗": "劉炯朗館",
    "總圖": "總圖書館",
    "cii育成": "創新育成中心",
}


def course_is_now(course: dict, now: datetime) -> bool:
    local = now.astimezone(TAIWAN_TIME)
    day = DAY_NAMES[local.weekday()]
    minute = local.hour * 60 + local.minute
    for period in course.get("course_time", {}).get(day, []):
        clock = PERIOD_TIMES.get(str(period))
        if not clock:
            continue
        start, end = clock.split("-")
        start_minute = int(start[:2]) * 60 + int(start[3:])
        end_minute = int(end[:2]) * 60 + int(end[3:])
        if start_minute <= minute < end_minute:
            return True
    return False


def place_for_room(room: str, places: list[dict]) -> dict | None:
    normalized = normalize_name(room)
    if not normalized:
        return None
    target = next(
        (name for alias, name in sorted(ROOM_ALIASES.items(), key=lambda item: -len(item[0]))
         if alias in normalized),
        None,
    )
    if target:
        matches = [place for place in places if normalize_name(place["name"]).startswith(normalize_name(target))]
    else:
        matches = [
            place for place in places
            if place["kind"] == "building"
            and len(normalize_name(place["name"])) >= 3
            and normalize_name(place["name"]) in normalized
        ]
    if not matches:
        return None
    # The catalogue is for NTHU; a few building names repeat on nearby campuses.
    return min(matches, key=lambda place: distance_m(24.793, 120.994, place["lat"], place["lon"]))


def infer_activity(
    lat: float,
    lon: float,
    accuracy_m: float | None,
    courses: list[dict],
    places: list[dict],
    now: datetime,
    radius_m: float = DEFAULT_MATCH_RADIUS_M,
    building: str | None = None,
) -> str:
    """Return a conservative public status; never guess when GPS is imprecise.

    ``building`` is the map building whose outline contains the position, if any.
    Being inside the outline is a stronger signal than distance to a label point.
    """
    if accuracy_m is None or accuracy_m > max(120, radius_m * 1.5):
        return "在線"
    building = (building or "").strip()

    for course in courses:
        if not course_is_now(course, now):
            continue
        for room in str(course.get("course_classroom") or "").split("、"):
            place = place_for_room(room, places)
            if not place:
                continue
            inside = building and normalize_name(place["name"]) == normalize_name(building)
            if inside or distance_m(lat, lon, place["lat"], place["lon"]) <= radius_m:
                return IN_CLASS.format(course["course_name"])

    # 宿舍的建築名稱是「X齋」（也有「信齋B」這類分棟）；圖書館在偷偷讀書（偷卷）
    if "齋" in building or "宿舍" in building:
        return RESTING
    if "圖書館" in building or "圖書資訊" in building:
        return STUDYING
    if building:
        return "在線"
    if nearby_place(lat, lon, "library", radius_m, places):
        return STUDYING
    if nearby_place(lat, lon, "dorm", radius_m, places):
        return RESTING
    return "在線"
