"""Fast building geometry for the campus map.

The bundled campus extract is used immediately. Other locations are fetched in
the background and cached in memory, so a slow map provider never blocks the UI.
"""
import json
import math
import time
import xml.etree.ElementTree as ET
import requests

from concurrent.futures import Future, ThreadPoolExecutor
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock


OSM_MAP_URL = "https://api.openstreetmap.org/api/0.6/map"
HEADERS = {"User-Agent": "CampusLifeAssistant/1.0 (building map)"}
CAMPUS_BBOX = (120.984, 24.782, 121.002, 24.802)  # NTHU main campus area
CAMPUS_FILE = Path(__file__).resolve().parents[2] / "data" / "campus_buildings.json"
SNAP_DEGREES = 0.002
SNAP_PADDING_METERS = 200
SUCCESS_TTL = 3600
FAILURE_TTL = 120

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="buildings")
_lock = Lock()
_remote_cache: dict[tuple[float, float, int], dict] = {}


def bbox_around(lat: float, lon: float, radius_m: int) -> tuple[float, float, float, float]:
    lat_delta = radius_m / 111_320
    lon_delta = radius_m / (111_320 * math.cos(math.radians(lat)))
    return lon - lon_delta, lat - lat_delta, lon + lon_delta, lat + lat_delta


def _height(tags: dict[str, str]) -> float:
    try:
        return max(float(tags["height"].removesuffix("m").strip()), 6)
    except (KeyError, ValueError):
        try:
            return max(float(tags.get("building:levels", "3")) * 3, 6)
        except ValueError:
            return 10


def parse_osm_buildings(content: bytes) -> list[dict]:
    """Convert the public OSM map XML to the small shape PyDeck needs."""
    root = ET.parse(BytesIO(content)).getroot()
    nodes = {
        node.attrib["id"]: (float(node.attrib["lon"]), float(node.attrib["lat"]))
        for node in root.findall("node")
    }
    ways = {way.attrib["id"]: way for way in root.findall("way")}
    buildings = []
    for way in root.findall("way"):
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")}
        if not tags.get("building") or tags["building"] == "no":
            continue
        polygon = [nodes[ref.attrib["ref"]] for ref in way.findall("nd") if ref.attrib["ref"] in nodes]
        if len(polygon) < 4:
            continue
        if polygon[0] != polygon[-1]:
            polygon.append(polygon[0])
        lons, lats = zip(*polygon)
        buildings.append({
            "polygon": polygon,
            "bbox": [min(lons), min(lats), max(lons), max(lats)],
            "h": _height(tags),
        })
    # Some campus buildings, including Delta Hall, are mapped as relations.
    # Their outer rings have no building tag, so the way loop above misses them.
    for relation in root.findall("relation"):
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in relation.findall("tag")}
        if not tags.get("building") or tags["building"] == "no":
            continue
        for member in relation.findall("member"):
            if member.attrib.get("type") != "way" or member.attrib.get("role") != "outer":
                continue
            way = ways.get(member.attrib.get("ref"))
            if way is None:
                continue
            polygon = [nodes[nd.attrib["ref"]] for nd in way.findall("nd") if nd.attrib["ref"] in nodes]
            if len(polygon) < 4 or polygon[0] != polygon[-1]:
                continue  # Open segments need stitching before they can be drawn.
            lons, lats = zip(*polygon)
            buildings.append({
                "polygon": polygon,
                "bbox": [min(lons), min(lats), max(lons), max(lats)],
                "h": _height(tags),
            })
    return buildings


def fetch_osm_buildings(bbox: tuple[float, float, float, float]) -> list[dict]:
    response = requests.get(
        OSM_MAP_URL,
        params={"bbox": ",".join(f"{value:.6f}" for value in bbox)},
        headers=HEADERS,
        timeout=(5, 30),
    )
    response.raise_for_status()
    return parse_osm_buildings(response.content)


@lru_cache(maxsize=2)
def _load_campus(mtime_ns: int) -> dict:
    del mtime_ns
    with CAMPUS_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def _campus_store() -> dict | None:
    try:
        return _load_campus(CAMPUS_FILE.stat().st_mtime_ns)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def _intersects(a: list[float], b: tuple[float, float, float, float]) -> bool:
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _nearby(buildings: list[dict], bbox: tuple[float, float, float, float]) -> list[dict]:
    return [building for building in buildings if _intersects(building["bbox"], bbox)]


def get_buildings(lat: float, lon: float, radius_m: int) -> tuple[list[dict], str]:
    """Return buildings and one of: local, cached, loading, unavailable."""
    wanted = bbox_around(lat, lon, radius_m)
    store = _campus_store()
    if store:
        west, south, east, north = store["bbox"]
        if west <= wanted[0] and south <= wanted[1] and east >= wanted[2] and north >= wanted[3]:
            return _nearby(store["buildings"], wanted), "local"

    snap_lat = round(round(lat / SNAP_DEGREES) * SNAP_DEGREES, 5)
    snap_lon = round(round(lon / SNAP_DEGREES) * SNAP_DEGREES, 5)
    key = (snap_lat, snap_lon, radius_m)
    now = time.monotonic()
    with _lock:
        entry = _remote_cache.get(key)
        if entry and entry.get("future"):
            future: Future = entry["future"]
            if not future.done():
                return [], "loading"
            try:
                rows = future.result()
                entry = {"rows": rows, "expires": now + SUCCESS_TTL}
            except Exception:
                # Background failures should never interrupt a map rerun.
                entry = {"rows": None, "expires": now + FAILURE_TTL}
            _remote_cache[key] = entry
        if entry and now < entry["expires"]:
            if entry["rows"] is None:
                return [], "unavailable"
            return _nearby(entry["rows"], wanted), "cached"
        if len(_remote_cache) >= 64:
            _remote_cache.clear()
        query_box = bbox_around(snap_lat, snap_lon, radius_m + SNAP_PADDING_METERS)
        _remote_cache[key] = {"future": _executor.submit(fetch_osm_buildings, query_box)}
    return [], "loading"


def refresh_campus_file() -> int:
    """Download the fixed public campus area once for instant app startup."""
    rows = fetch_osm_buildings(CAMPUS_BBOX)
    data = {"source": "OpenStreetMap", "bbox": CAMPUS_BBOX, "built_at": int(time.time()), "buildings": rows}
    temporary = CAMPUS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(CAMPUS_FILE)
    _load_campus.cache_clear()
    return len(rows)


if __name__ == "__main__":
    print(f"Saved {refresh_campus_file()} campus buildings to {CAMPUS_FILE}")
