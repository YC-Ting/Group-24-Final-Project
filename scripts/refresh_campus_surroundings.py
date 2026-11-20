"""Bundle a flat street and land-use map around NTHU from OpenStreetMap."""

from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import requests


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "static/campus_surroundings.json"
OSM = "https://api.openstreetmap.org/api/0.6/map"
LONS = [120.967, 120.984, 121.001, 121.017]
LATS = [24.774, 24.794, 24.813]
ROADS = {
    "motorway": "main", "trunk": "main", "primary": "main", "secondary": "main",
    "tertiary": "main", "residential": "local", "unclassified": "local",
    "living_street": "local", "service": "local", "pedestrian": "path", "cycleway": "path",
}


def download(bounds):
    response = requests.get(OSM, params={"bbox": ",".join(map(str, bounds))},
                            headers={"User-Agent": "CampusLifeAssistant/1.0 (offline surrounding map)"},
                            timeout=(5, 35))
    response.raise_for_status()
    return ET.fromstring(response.content)


def group_features(features):
    groups = defaultdict(list)
    for feature in features:
        groups[feature["properties"]["kind"], feature["geometry"]["type"]].append(feature["geometry"]["coordinates"])
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": f"Multi{geometry}", "coordinates": coordinates},
         "properties": {"kind": kind}}
        for (kind, geometry), coordinates in sorted(groups.items())
    ]}


def bundle(roots):
    nodes, ways = {}, {}
    for root in roots:
        nodes.update((node.attrib["id"], [round(float(node.attrib["lon"]), 6),
                    round(float(node.attrib["lat"]), 6)]) for node in root.findall("node"))
        ways.update((way.attrib["id"], way) for way in root.findall("way"))
    features = []
    for way in ways.values():
        tags = {tag.attrib["k"]: tag.attrib["v"] for tag in way.findall("tag")}
        kind = ROADS.get(tags.get("highway"))
        geometry = "LineString"
        if not kind and tags.get("waterway") in {"river", "stream", "canal"}:
            kind = "stream"
        if not kind and (tags.get("natural") in {"water", "wood"} or tags.get("landuse") in {"forest", "grass"}
                         or tags.get("leisure") == "park"):
            geometry = "Polygon"
            kind = "water" if tags.get("natural") == "water" else "green"
        if not kind:
            continue
        refs = [nd.attrib["ref"] for nd in way.findall("nd")]
        if any(node not in nodes for node in refs):
            continue
        coordinates = [nodes[ref] for ref in refs]
        if len(coordinates) < 2:
            continue
        if geometry == "Polygon":
            if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
                continue
            coordinates = [coordinates]
        features.append({"type": "Feature", "geometry": {"type": geometry, "coordinates": coordinates},
                         "properties": {"kind": kind}})
    return group_features(features)


if __name__ == "__main__":
    bounds = [(w, s, e, n) for w, e in zip(LONS, LONS[1:]) for s, n in zip(LATS, LATS[1:])]
    with ThreadPoolExecutor(max_workers=3) as pool:
        data = bundle(pool.map(download, bounds))
    OUTPUT.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Saved {sum(len(feature['geometry']['coordinates']) for feature in data['features'])} street and landscape features")
