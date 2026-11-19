"""Build approximate shuttle legs along the bundled OpenStreetMap streets."""

from collections import defaultdict
from heapq import heappop, heappush
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TIMETABLE = ROOT / "data/campus_bus.json"
SCENERY = ROOT / "data/campus_scenery.json"
OUTPUT = ROOT / "data/campus_bus_paths.json"
# 校方公告：紅線下山方向改停竹師教育學院大樓前。
RED_SOUTH_STOP = (120.9904981, 24.7857687)


def metres(a, b):
    return math.hypot((b[0] - a[0]) * 101060, (b[1] - a[1]) * 111320)


def shortest_path(graph, start, finish):
    queue = [(0, start)]
    distances, previous = {start: 0}, {}
    while queue:
        distance, point = heappop(queue)
        if point == finish:
            path = [finish]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return path[::-1]
        if distance > distances[point]:
            continue
        for neighbor, length in graph[point].items():
            candidate = distance + length
            if candidate < distances.get(neighbor, math.inf):
                distances[neighbor], previous[neighbor] = candidate, point
                heappush(queue, (candidate, neighbor))
    raise ValueError(f"No connected campus roads from {start} to {finish}")


def build_paths(timetable, roads):
    graph = defaultdict(dict)
    for road in roads:
        if road["properties"]["class"] != "street":
            continue
        coordinates = [tuple(point) for point in road["geometry"]["coordinates"]]
        for a, b in zip(coordinates, coordinates[1:]):
            graph[a][b] = graph[b][a] = metres(a, b)

    paths = {}
    for line, route in timetable["routes"].items():
        stops = [entry["stop"] for entry in route["sequence"]]
        points = [(timetable["stops"][stop]["lng"], timetable["stops"][stop]["lat"]) for stop in stops]
        if line == "紅線":
            points[stops.index("南門停車場")] = RED_SOUTH_STOP
        nodes = [min(graph, key=lambda point: metres(stop, point)) for stop in points]
        paths[line] = [shortest_path(graph, a, b) for a, b in zip(nodes, nodes[1:])]
    return paths


if __name__ == "__main__":
    timetable = json.loads(TIMETABLE.read_text(encoding="utf-8"))
    roads = json.loads(SCENERY.read_text(encoding="utf-8"))["roads"]["features"]
    paths = build_paths(timetable, roads)
    OUTPUT.write_text(json.dumps(paths, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for line, legs in paths.items():
        print(f"{line}: {[round(sum(metres(a,b) for a,b in zip(leg,leg[1:]))) for leg in legs]} metres")
