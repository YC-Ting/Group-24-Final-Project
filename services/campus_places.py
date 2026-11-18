"""Named campus places from a bundled OpenStreetMap extract."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
import json
import math
import re
import time
import xml.etree.ElementTree as ET

import requests

from services.buildings import CAMPUS_BBOX, HEADERS, OSM_MAP_URL


PLACES_FILE = Path(__file__).parent.parent / "data" / "campus_places.json"


def normalize_name(value: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]", "", value).lower()


def parse_named_places(content: bytes) -> list[dict]:
    root = ET.parse(BytesIO(content)).getroot()
    nodes = {
        node.attrib["id"]: (float(node.attrib["lat"]), float(node.attrib["lon"]))
        for node in root.findall("node")
    }
    places = []
    for way in root.findall("way"):
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")}
        name = tags.get("name", "").strip()
        if not name or (not tags.get("building") and tags.get("amenity") != "library"):
            continue
        points = [nodes[nd.attrib["ref"]] for nd in way.findall("nd") if nd.attrib["ref"] in nodes]
        if len(points) < 3:
            continue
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
            "lat": round(sum(p[0] for p in points) / len(points), 7),
            "lon": round(sum(p[1] for p in points) / len(points), 7),
        })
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
