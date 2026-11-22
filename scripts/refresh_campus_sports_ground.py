"""Bundle the running track west of the NTHU swimming pool and gyms."""

import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import requests


ROOT = Path(__file__).resolve().parents[1]
OSM = "https://api.openstreetmap.org/api/0.6"
OUTPUT = ROOT / "data/campus_sports_ground.geojson"


def load_rings(endpoint):
    response = requests.get(f"{OSM}/{endpoint}/full", timeout=(5, 20))
    response.raise_for_status()
    root = ET.fromstring(response.content)
    nodes = {node.attrib["id"]: [float(node.attrib["lon"]), float(node.attrib["lat"])]
             for node in root.findall("node")}
    return {way.attrib["id"]: [nodes[nd.attrib["ref"]] for nd in way.findall("nd")]
            for way in root.findall("way")}


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def ray_distance(ring, center, ray):
    hits = []
    for start, finish in zip(ring, ring[1:]):
        delta = (start[0] - center[0], start[1] - center[1])
        edge = (finish[0] - start[0], finish[1] - start[1])
        divisor = cross(ray, edge)
        if abs(divisor) < 1e-12:
            continue
        t = cross(delta, edge) / divisor
        side = cross(delta, ray) / divisor
        if t > 0 and 0 <= side <= 1:
            hits.append(t)
    return min(hits)


def sports_ground(outer, inner, pitch):
    center = [sum(point[i] for point in pitch[:-1]) / (len(pitch) - 1) for i in (0, 1)]
    lanes = [[] for _ in range(5)]
    for i in range(128):
        angle = 2 * math.pi * i / 128
        ray = (math.cos(angle), math.sin(angle))
        a, b = ray_distance(inner, center, ray), ray_distance(outer, center, ray)
        for index, lane in enumerate(lanes, 1):
            radius = a + (b - a) * index / (len(lanes) + 1)
            lane.append([round(c + d * radius, 7) for c, d in zip(center, ray)])
    for line in lanes:
        line.append(line[0])
    geometry = [
        ("infield", "Polygon", [inner]), ("pitch", "Polygon", [pitch]),
        ("track", "Polygon", [outer, inner]), ("lanes", "MultiLineString", lanes),
    ]
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"kind": kind},
         "geometry": {"type": shape, "coordinates": coords}}
        for kind, shape, coords in geometry
    ]}


if __name__ == "__main__":
    track = load_rings("relation/3809891")
    pitch = load_rings("way/287246256")["287246256"]
    data = sports_ground(track["35157050"], track["287246255"], pitch)
    OUTPUT.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
