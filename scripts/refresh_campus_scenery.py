"""Build the compact, offline campus landscape from an OSM map extract.

Run from the project root: python scripts/refresh_campus_scenery.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.campus_map.buildings import CAMPUS_BBOX, CAMPUS_FILE, HEADERS, OSM_MAP_URL
from services.campus_map.campus_places import point_in_polygon


OUTPUT = Path(__file__).resolve().parents[1] / "data" / "campus_scenery.json"
SOURCE = Path(__file__).resolve().parents[1] / "data" / "_campus_source.osm"


def _tags(element):
    return {tag.get("k"): tag.get("v") for tag in element.findall("tag")}


def _join_rings(segments):
    """Join the open ways of a multipolygon relation into closed rings."""
    remaining = [list(segment) for segment in segments if len(segment) > 1]
    rings = []
    while remaining:
        ring = remaining.pop(0)
        while ring[0] != ring[-1]:
            for index, segment in enumerate(remaining):
                if ring[-1] == segment[0]:
                    ring.extend(segment[1:])
                elif ring[-1] == segment[-1]:
                    ring.extend(reversed(segment[:-1]))
                elif ring[0] == segment[-1]:
                    ring = segment[:-1] + ring
                elif ring[0] == segment[0]:
                    ring = list(reversed(segment[1:])) + ring
                else:
                    continue
                remaining.pop(index)
                break
            else:
                raise ValueError("OSM campus boundary has disconnected ways")
        rings.append(ring)
    return rings


def _meters(lon, lat):
    return lon * 111_320 * math.cos(math.radians(24.793)), lat * 111_320


def _degrees(x, y):
    return x / (111_320 * math.cos(math.radians(24.793))), y / 111_320


def _sample_line(points, interval=17):
    xy = [_meters(*point) for point in points]
    distance = 0.0
    next_sample = interval / 2
    for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        while length and next_sample <= distance + length:
            fraction = (next_sample - distance) / length
            yield _degrees(x1 + (x2 - x1) * fraction, y1 + (y2 - y1) * fraction)
            next_sample += interval
        distance += length


def _sample_wood(polygon, interval=26):
    xy = [_meters(*point) for point in polygon]
    west, east = min(x for x, _ in xy), max(x for x, _ in xy)
    south, north = min(y for _, y in xy), max(y for _, y in xy)
    x = math.floor(west / interval) * interval + interval / 2
    while x < east:
        y = math.floor(south / interval) * interval + interval / 2
        while y < north:
            lon, lat = _degrees(x, y)
            if point_in_polygon(lon, lat, polygon):
                yield lon, lat
            y += interval
        x += interval


def build_scenery(content: bytes, buildings: list[dict]) -> dict:
    root = ET.fromstring(content)
    nodes = {node.get("id"): (float(node.get("lon")), float(node.get("lat"))) for node in root.findall("node")}
    ways = {way.get("id"): way for way in root.findall("way")}
    campus = next(
        relation for relation in root.findall("relation")
        if relation.get("id") == "3605515" and _tags(relation).get("amenity") == "university"
    )
    segments = [
        [nd.get("ref") for nd in ways[member.get("ref")].findall("nd")]
        for member in campus.findall("member")
        if member.get("type") == "way" and member.get("role") == "outer" and member.get("ref") in ways
    ]
    boundary = [[[round(nodes[ref][0], 7), round(nodes[ref][1], 7)] for ref in ring] for ring in _join_rings(segments)]

    ground = []
    roads = []
    tree_candidates = []
    for node in root.findall("node"):
        if _tags(node).get("natural") == "tree":
            tree_candidates.append(nodes[node.get("id")])

    for way in ways.values():
        tags = _tags(way)
        points = [nodes[nd.get("ref")] for nd in way.findall("nd") if nd.get("ref") in nodes]
        if len(points) < 2:
            continue
        highway = tags.get("highway")
        if highway in {"service", "residential", "tertiary", "secondary", "living_street", "unclassified", "pedestrian", "footway", "path", "steps", "cycleway"}:
            road_class = "path" if highway in {"pedestrian", "footway", "path", "steps", "cycleway"} else "street"
            roads.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": points}, "properties": {"class": road_class}})

        if tags.get("natural") == "tree_row":
            tree_candidates.extend(_sample_line(points))

        if len(points) < 4 or points[0] != points[-1]:
            continue
        kind = None
        if tags.get("natural") == "water":
            kind = "water"
        elif tags.get("natural") in {"wood", "scrub"} or tags.get("landuse") == "forest":
            kind = "wood"
            tree_candidates.extend(_sample_wood(points))
        elif tags.get("landuse") in {"grass", "meadow", "recreation_ground"} or tags.get("leisure") in {"park", "garden"}:
            kind = "grass"
        if kind:
            ground.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [points]}, "properties": {"kind": kind}})

    trees = []
    used = set()
    for lon, lat in tree_candidates:
        if not any(point_in_polygon(lon, lat, ring) for ring in boundary):
            continue
        x, y = _meters(lon, lat)
        grid = (round(x / 7), round(y / 7))
        if grid in used:
            continue
        if any(
            building["bbox"][0] <= lon <= building["bbox"][2]
            and building["bbox"][1] <= lat <= building["bbox"][3]
            and point_in_polygon(lon, lat, building["polygon"])
            for building in buildings
        ):
            continue
        used.add(grid)
        trees.append([round(lon, 7), round(lat, 7)])

    return {
        "source": "OpenStreetMap",
        "campus_relation": 3605515,
        "boundary": boundary,
        "ground": {"type": "FeatureCollection", "features": ground},
        "roads": {"type": "FeatureCollection", "features": roads},
        "trees": trees,
    }


if __name__ == "__main__":
    if SOURCE.exists():
        content = SOURCE.read_bytes()
    else:
        response = requests.get(
            OSM_MAP_URL,
            params={"bbox": ",".join(map(str, CAMPUS_BBOX))},
            headers=HEADERS,
            timeout=(5, 60),
        )
        response.raise_for_status()
        content = response.content
    buildings = json.loads(CAMPUS_FILE.read_text(encoding="utf-8"))["buildings"]
    scenery = build_scenery(content, buildings)
    OUTPUT.write_text(json.dumps(scenery, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {len(scenery['boundary'])} campus rings, {len(scenery['ground']['features'])} ground areas, "
          f"{len(scenery['roads']['features'])} roads, {len(scenery['trees'])} trees to {OUTPUT}")
