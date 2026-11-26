"""Choose readable building labels for the current campus map view."""

from services.campus_map.campus_places import distance_m


DISPLAY_NAMES = {
    "總圖書館": "圖書館",
    "第二綜合大樓": "綜二館",
    "第三綜合大樓": "綜三館",
    "第一綜合大樓: 行政大樓": "綜一館",
    "生命科學二館": "生科二館",
    "生命科學一館": "生科一館",
    "創新育成中心": "育成中心",
}
PRIORITY_NAMES = (
    "台達館", "總圖書館", "第二綜合大樓", "劉炯朗館", "教育館",
    "第三綜合大樓", "工程一館", "台積館", "物理館", "化學館",
    "生命科學二館", "創新育成中心", "風雲樓",
)
PRIORITY = {name: len(PRIORITY_NAMES) - index for index, name in enumerate(PRIORITY_NAMES)}


def select_map_labels(
    places: list[dict], lat: float, lon: float, radius_m: int, density: str = "精簡",
) -> list[dict]:
    if density == "關閉":
        return []
    limit = 18 if density == "完整" else 8
    separation = 55 if density == "完整" else 105
    candidates = []
    for place in places:
        if place["kind"] not in ("building", "library", "dorm"):
            continue
        distance = distance_m(lat, lon, place["lat"], place["lon"])
        if distance > radius_m * 1.05:
            continue
        priority = PRIORITY.get(place["name"], 0)
        if place["kind"] == "library":
            priority += 6
        candidates.append((priority, distance, place))
    candidates.sort(key=lambda item: (-item[0], item[1], item[2]["name"]))

    selected = []
    for priority, _, place in candidates:
        if len(selected) >= limit:
            break
        if any(distance_m(place["lat"], place["lon"], chosen["lat"], chosen["lon"]) < separation for chosen in selected):
            continue
        display_name = DISPLAY_NAMES.get(place["name"], place["name"])
        if len(display_name) > 8:
            display_name = display_name[:7] + "…"
        selected.append({**place, "display_name": display_name, "priority": priority})
    return selected
