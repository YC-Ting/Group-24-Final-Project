"""通勤頁的示意地圖與地圖搜尋用的地點清單。

兩者都只含公開的校園幾何資料，不需要登入，可以讓瀏覽器快取。
座標先用 Ramer–Douglas–Peucker 簡化、四捨五入到 5 位小數（約 1 公尺），
整份資料壓縮後只有幾十 KB。
"""

import math
from functools import lru_cache

from services.campus_map.campus_render import campus_scene
from services.campus_map.campus_route import street_graph, walking_route
from services.commute.campus_bus import campus_bus_paths, load_campus_bus, load_nanda
from services.commute.ubike import NTHU_STATIONS

GENERIC_BUILDING = "校園建築"
# 示意地圖的範圍：校本部。南大校區的站點在範圍外，前端會畫在左側邊緣並加上箭頭。
VIEW = {"west": 120.9842, "east": 121.0003, "south": 24.7826, "north": 24.7985}


def _perpendicular(point, start, end):
    if start == end:
        return math.dist(point, start)
    (x, y), (x1, y1), (x2, y2) = point, start, end
    return abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / math.dist(start, end)


def simplify(points, tolerance):
    """Ramer–Douglas–Peucker：保留形狀，去掉幾乎在同一直線上的點。"""
    if len(points) < 3:
        return list(points)
    index, distance = max(((i, _perpendicular(points[i], points[0], points[-1])) for i in range(1, len(points) - 1)),
                          key=lambda item: item[1])
    if distance <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def _round(points):
    return [[round(x, 5), round(y, 5)] for x, y in points]


def _inside(points):
    return any(VIEW["west"] <= x <= VIEW["east"] and VIEW["south"] <= y <= VIEW["north"] for x, y in points)


# 南大區間車時刻表上的站名 -> 地圖上的校園公車站；南大校區校門口在校本部地圖範圍外
SHUTTLE_STOP_ALIASES = {"人社院/生科館": "人社院", "竹師教育學院大樓/南門停車場": "南門停車場"}
NANDA_GATE = (120.9652, 24.7941)


def _shuttle_stop(name, stops):
    name = name.split("(")[0].strip()
    name = SHUTTLE_STOP_ALIASES.get(name, name)
    if name.startswith("南大校區"):
        return "南大校區", NANDA_GATE
    stop = stops.get(name)
    return (name, (stop["lng"], stop["lat"])) if stop else (name, None)


def shuttle_routes(nanda, bus):
    """南大區間車每條路線的站點座標與沿著校園道路的行駛路線，給通勤頁畫示意地圖。"""
    stops = bus.get("stops", {})
    graph = street_graph()
    result = {}
    for direction, info in nanda.get("directions", {}).items():
        result[direction] = {}
        for name, description in info.get("routes", {}).items():
            points = [_shuttle_stop(part, stops) for part in description.split("→") if part.strip()]
            points = [(label, position) for label, position in points if position]
            path = []
            for (_, start), (_, end) in zip(points, points[1:]):
                try:
                    leg = walking_route(start, end, graph)["path"]
                except ValueError:
                    leg = [list(start), list(end)]
                path.extend(leg if not path else leg[1:])
            result[direction][name] = {"stops": [{"name": label, "position": [round(position[0], 5), round(position[1], 5)]}
                                                 for label, position in points],
                                       "path": _round(simplify(path, 0.00002)) if path else []}
    return result


@lru_cache(maxsize=1)
def transport_geometry():
    scene = campus_scene()
    streets = []
    for feature in scene["roads"]["features"]:
        if feature["properties"].get("class") != "street":
            continue
        line = feature["geometry"]["coordinates"]
        if _inside(line):
            streets.append(_round(simplify(line, 0.00003)))
    buildings = []
    for feature in scene["buildings"]["features"]:
        ring = feature["geometry"]["coordinates"][0]
        if feature["properties"].get("campus") and _inside(ring):
            buildings.append(_round(simplify(ring, 0.00002)))
    boundary = [_round(simplify(ring, 0.00003)) for ring in
                (feature["geometry"]["coordinates"][0] for feature in scene["boundary"]["features"])]
    bus = load_campus_bus() or {}
    paths = {line: [_round(simplify(leg, 0.00002)) for leg in legs] for line, legs in campus_bus_paths().items()}
    nanda = load_nanda() or {}
    return {
        "view": VIEW,
        "boundary": boundary,
        "streets": streets,
        "buildings": buildings,
        "bus": {
            "stops": {name: [round(stop["lng"], 5), round(stop["lat"], 5)] for name, stop in bus.get("stops", {}).items()},
            "routes": {line: {"direction": route.get("direction", ""),
                              "stops": [step["stop"] for step in route.get("sequence", [])],
                              "minutes": [step.get("offset", 0) for step in route.get("sequence", [])]}
                       for line, route in bus.get("routes", {}).items()},
            "paths": paths,
        },
        "shuttle": {direction: {"from": info.get("from", ""), "to": info.get("to", ""), "routes": info.get("routes", {})}
                    for direction, info in nanda.get("directions", {}).items()},
        "shuttle_maps": shuttle_routes(nanda, bus),
        "shuttle_note": nanda.get("note", ""),
        "bikes": [{"station_no": no, "name": name, "lat": lat, "lng": lng, "total": total}
                  for no, name, lat, lng, total in NTHU_STATIONS],
    }


def _centroid(ring):
    points = ring[:-1] if ring[0] == ring[-1] else ring
    return sum(point[0] for point in points) / len(points), sum(point[1] for point in points) / len(points)


@lru_cache(maxsize=1)
def search_places():
    """地圖搜尋的候選地點：地圖標籤、有名字的建築、公車站與 YouBike 站。"""
    scene = campus_scene()
    places = {}
    for label in scene["labels"]:
        places.setdefault(label["name"], {"name": label["name"], "kind": label.get("kind", "building"),
                                          "lon": round(label["lon"], 6), "lat": round(label["lat"], 6)})
    for feature in scene["buildings"]["features"]:
        name = feature["properties"].get("name")
        if name and name != GENERIC_BUILDING and name not in places:
            lon, lat = _centroid(feature["geometry"]["coordinates"][0])
            places[name] = {"name": name, "kind": "building", "lon": round(lon, 6), "lat": round(lat, 6)}
    for name, stop in (load_campus_bus() or {}).get("stops", {}).items():
        places.setdefault(name, {"name": name, "kind": "bus", "lon": round(stop["lng"], 6), "lat": round(stop["lat"], 6)})
    for _, name, lat, lng, _ in NTHU_STATIONS:
        places.setdefault(name, {"name": name, "kind": "bike", "lon": lng, "lat": lat})
    return sorted(places.values(), key=lambda place: place["name"])
