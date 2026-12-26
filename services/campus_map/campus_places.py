"""Named campus places from a bundled OpenStreetMap extract."""

import json
import math
import re
import time
import xml.etree.ElementTree as ET
import requests

from io import BytesIO
from pathlib import Path
from functools import lru_cache

from services.campus_map.buildings import CAMPUS_BBOX, HEADERS, OSM_MAP_URL


PLACES_FILE = Path(__file__).resolve().parents[2] / "data" / "campus_places.json"


def normalize_name(value: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]", "", value).lower()


def point_in_polygon(lon: float, lat: float, polygon: list[list[float]]) -> bool:
    inside = False
    previous = polygon[-1]
    for current in polygon:
        x1, y1 = current
        x2, y2 = previous
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
        previous = current
    return inside


def _label_point(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Keep a label inside concave roof outlines instead of using an exterior mean."""
    lat = sum(point[0] for point in points) / len(points)
    lon = sum(point[1] for point in points) / len(points)
    polygon = [[point[1], point[0]] for point in points]
    if point_in_polygon(lon, lat, polygon):
        return lat, lon
    lat = (min(point[0] for point in points) + max(point[0] for point in points)) / 2
    crossings = sorted(
        x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
        for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
        if (y1 > lat) != (y2 > lat)
    )
    intervals = [(crossings[i + 1] - crossings[i], crossings[i], crossings[i + 1]) for i in range(0, len(crossings) - 1, 2)]
    if intervals:
        _, west, east = max(intervals)
        return lat, (west + east) / 2
    return points[0]


def parse_named_places(content: bytes) -> list[dict]:
    root = ET.parse(BytesIO(content)).getroot()
    nodes = {
        node.attrib["id"]: (float(node.attrib["lat"]), float(node.attrib["lon"]))
        for node in root.findall("node")
    }
    ways = {way.attrib["id"]: way for way in root.findall("way")}
    places = []

    def add_place(tags: dict[str, str], points: list[tuple[float, float]]) -> None:
        name = tags.get("name", "").strip()
        if not name or (not tags.get("building") and tags.get("amenity") != "library"):
            return
        if len(points) < 3:
            return
        if points[0] == points[-1]:
            points = points[:-1]
        lat, lon = _label_point(points)
        kind = "building"
        if tags.get("amenity") == "library" or "圖書館" in name or "圖書資訊中心" in name:
            kind = "library"
        elif tags.get("building") == "dormitory" or "宿舍" in name or name.endswith("齋"):
            kind = "dorm"
        aliases = [tags[key].strip() for key in ("alt_name", "short_name", "name:en") if tags.get(key)]
        places.append({
            "name": name,
            "aliases": aliases,
            "kind": kind,
            "lat": round(lat, 7),
            "lon": round(lon, 7),
        })

    for way in ways.values():
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")}
        points = [nodes[nd.attrib["ref"]] for nd in way.findall("nd") if nd.attrib["ref"] in nodes]
        add_place(tags, points)
    for relation in root.findall("relation"):
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in relation.findall("tag")}
        for member in relation.findall("member"):
            if member.attrib.get("type") != "way" or member.attrib.get("role") != "outer":
                continue
            way = ways.get(member.attrib.get("ref"))
            if way is None:
                continue
            points = [nodes[nd.attrib["ref"]] for nd in way.findall("nd") if nd.attrib["ref"] in nodes]
            if len(points) >= 4 and points[0] == points[-1]:
                add_place(tags, points)
    return places


@lru_cache(maxsize=2)
def _load_places(mtime_ns: int) -> list[dict]:
    del mtime_ns
    with PLACES_FILE.open(encoding="utf-8") as file:
        return json.load(file)["places"]


def load_places() -> list[dict]:
    try:
        return _load_places(PLACES_FILE.stat().st_mtime_ns)
    except (FileNotFoundError, OSError, ValueError, KeyError):
        return []


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1, math.sqrt(a)))


def nearby_place(lat: float, lon: float, kind: str, radius_m: float, places: list[dict]) -> dict | None:
    candidates = (
        (distance_m(lat, lon, place["lat"], place["lon"]), place)
        for place in places if place["kind"] == kind
    )
    distance, place = min(candidates, default=(float("inf"), None), key=lambda item: item[0])
    return place if distance <= radius_m else None


def refresh_places_file() -> int:
    response = requests.get(
        OSM_MAP_URL,
        params={"bbox": ",".join(f"{value:.6f}" for value in CAMPUS_BBOX)},
        headers=HEADERS,
        timeout=(5, 30),
    )
    response.raise_for_status()
    places = parse_named_places(response.content)
    payload = {"source": "OpenStreetMap", "bbox": CAMPUS_BBOX, "built_at": int(time.time()), "places": places}
    temporary = PLACES_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(PLACES_FILE)
    _load_places.cache_clear()
    return len(places)


if __name__ == "__main__":
    print(f"Saved {refresh_places_file()} named places to {PLACES_FILE}")
