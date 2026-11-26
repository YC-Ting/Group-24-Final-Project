"""Prepare the static campus geometry consumed by the 2D and 3D maps."""

from dataclasses import dataclass
from math import ceil, cos, floor, hypot, pi, radians, sin


METRES_PER_LATITUDE = 111_320
CONSTRUCTION_NAME = "大禮堂"
MATERIALS = {
    "總圖書館": ("#f2ede2", "#a9babd", 16),
    "工程一館": ("#dcb6a3", "#d9cdbf", 34),
    "台達館": ("#e2ddd2", "#93a7a8", 34),
    "新齋": ("#d8b2a0", "#bdb6a8", None),
    "靜齋": ("#ece5d5", "#b8b6aa", None),
    "名人堂": ("#e0cbb5", "#a99282", None),
}
ROOFS = ("#b7c6c6", "#d2ac99", "#bccbb9", "#cbc3b4", "#adbec4")
CANOPIES = ("#a8c49c", "#93b690", "#bcd3a5", "#ecc8cb", "#9fc2a3", "#b2cba0", "#8fb08f")


def feature_collection(features):
    return {"type": "FeatureCollection", "features": list(features)}


def polygon_geometry(points):
    return {"type": "Polygon", "coordinates": [[*points, points[0]]]}


def polygon_feature(points, **properties):
    return {"type": "Feature", "geometry": polygon_geometry(points), "properties": properties}


def model_point(point):
    # Retain millimetre precision without transferring float round-off to the browser.
    return [round(coordinate, 8) for coordinate in point]


def longitude_metres(latitude):
    return METRES_PER_LATITUDE * cos(radians(latitude))


def building_models(buildings):
    """Choose visible footprints and apply schematic heights and materials."""
    for feature in buildings:
        props = feature["properties"]
        name = props["name"]
        campus = props["campus"]
        if name == CONSTRUCTION_NAME or (campus and name == "校園建築"):
            continue
        west, south, *_ = props["bbox"]
        roof_index = abs(floor((west * 7 + south * 13) * 1e4 + 0.5)) % len(ROOFS)
        default = ("#f3efe5", ROOFS[roof_index], None) if campus else (props["color"], "#d9d6c9", None)
        wall, roof, height = MATERIALS.get(name, default)
        height = (height or max(10.8, min(36, props["height"] * 1.45))) if campus else 0
        properties = dict(props, color=wall, roof_color=roof, height=height)
        ring = feature["geometry"]["coordinates"][0]
        # This surveyed footprint lets the reading wing, atrium and stacks have separate heights.
        if name == "總圖書館" and len(ring) == 25 and (ring[0][0], ring[16][0]) == (120.9945693, 120.9944338):
            sections = (
                (ring[3:18], 16, wall, roof),
                ([ring[2], ring[3], *ring[17:20]], 12, "#a9c3c4", "#c5d6d5"),
                ([*ring[:3], *ring[19:-1]], 28, wall, roof),
            )
            for outline, top, color, roof_color in sections:
                yield polygon_feature(outline, **dict(properties, height=top, color=color, roof_color=roof_color))
        else:
            yield dict(feature, properties=properties)


@dataclass(frozen=True)
class Edge:
    start: tuple[float, float]
    end: tuple[float, float]
    dx: float
    dy: float
    length: float

    def inset(self, fraction, distance, longitude_scale, outward=1):
        normal = outward * distance / self.length
        return [
            self.start[0] + (self.end[0] - self.start[0]) * fraction - self.dy * normal / longitude_scale,
            self.start[1] + (self.end[1] - self.start[1]) * fraction + self.dx * normal / METRES_PER_LATITUDE,
        ]

    def strip(self, start, end, inner, outer, longitude_scale, outward=1):
        return [
            self.inset(start, inner, longitude_scale, outward),
            self.inset(end, inner, longitude_scale, outward),
            self.inset(end, outer, longitude_scale, outward),
            self.inset(start, outer, longitude_scale, outward),
        ]


def perimeter_edges(ring, longitude_scale):
    for first, second in zip(ring, ring[1:]):
        dx = (second[0] - first[0]) * longitude_scale
        dy = (second[1] - first[1]) * METRES_PER_LATITUDE
        length = hypot(dx, dy)
        if length > 0:
            yield Edge(tuple(first), tuple(second), dx, dy, length)


def construction_model(buildings, place):
    if place is None:
        return None
    site = next((item for item in buildings if item["properties"]["name"] == CONSTRUCTION_NAME), None)
    if site is None:
        return None
    ring = site["geometry"]["coordinates"][0]
    lon, lat = place
    longitude_scale = longitude_metres(lat)

    def box(x, y, width, depth, base, top, color):
        points = [
            [lon + px / longitude_scale, lat + py / METRES_PER_LATITUDE]
            for px, py in ((x, y), (x + width, y), (x + width, y + depth), (x, y + depth))
        ]
        return polygon_feature(points, base=base, top=top, color=color)

    ground = polygon_feature(ring[:-1], base=0, top=0.2, color="#c5a37d")
    fence = [
        polygon_feature(edge.strip(0, 1, 0.3, -0.3, longitude_scale), base=0, top=2.5, color="#655a70")
        for edge in perimeter_edges(ring, longitude_scale)
    ]
    return feature_collection([
        ground,
        *fence,
        box(-6, 5, 10, 7, 0.2, 0.65, "#8e725e"),
        box(3, 9, 4, 4, 0.2, 1, "#887d74"),
        box(4, 10, 2, 2, 1, 17, "#e5a630"),
        box(-9, 10, 21, 2, 16, 18, "#e5a630"),
        box(10, 9.5, 3, 3, 14.5, 17, "#655a70"),
    ])


def tree_models(trees):
    for index, (source_lon, source_lat) in enumerate(trees):
        offset_x = (sin(index * 18.71) + sin(index * 5.37)) * 3.2
        offset_y = (cos(index * 12.43) + sin(index * 8.91)) * 3.2
        lon = source_lon + offset_x / longitude_metres(source_lat)
        lat = source_lat + offset_y / METRES_PER_LATITUDE
        longitude_scale = longitude_metres(lat)
        scale = 1.55 + (0.5 + 0.5 * sin(index * 7.63)) * 0.95
        deciduous = index % 5 != 0
        canopy = CANOPIES[index % len(CANOPIES)]
        # Rotate the octagon and mirror opposite corners to center each tier over the trunk.
        offsets = []
        for side in range(8):
            angle = side * pi / 4 + index * 0.41
            irregularity = 0.88 + 0.17 * (1 + sin(index * 13 + (side % 4) * 7))
            offsets.append((cos(angle) * irregularity / longitude_scale, sin(angle) * irregularity / METRES_PER_LATITUDE))
        tiers = (
            ("trunk", 0.76, 0, 3.45, "#a08b70"),
            ("lower", 3.85 if deciduous else 2.8, 2.2, 5.5, canopy if deciduous else "#7a9e86"),
            ("upper", 2.95 if deciduous else 1.9, 5.1, 7.5, canopy if deciduous else "#668c76"),
        )
        for tier, radius, base, height, color in tiers:
            points = [model_point((lon + dx * radius * scale, lat + dy * radius * scale)) for dx, dy in offsets]
            yield polygon_feature(points, tier=tier, base=base * scale, height=height * scale, color=color)


def extrusion_anchor(points):
    """Mirror MapLibre's center for a polygon extrusion."""
    return model_point(sum(coordinate) / len(points) for coordinate in zip(*points))


def foundation_parts(edges, outward, longitude_scale, wall):
    for edge in edges:
        # Each footing sits at the local terrain elevation of a short stretch of wall.
        count = ceil(edge.length / 7)
        for index in range(count):
            points = edge.strip(index / count, (index + 1) / count, -0.7, 0.05, longitude_scale, outward)
            yield {"wall": wall, "anchor": extrusion_anchor(points),
                   "geometry": polygon_geometry([model_point(point) for point in points])}


def window_rows(height, max_floors):
    floors = max(1, min(9, floor((height - 1.2) / 3.2)))
    visible = min(floors, max_floors)
    for row in range(visible):
        position = floor(row * (floors - 1) / (visible - 1) + 0.5) if visible > 1 else 0
        base = position * 3.2 + 1.4
        yield {"base": base, "top": min(base + 1.45, height - 0.35)}


def window_columns(edges, outward, longitude_scale, wall, props, compact):
    color = "#8fb0b6" if props["name"] == "總圖書館" else "#a3b9b8"
    rows = list(window_rows(props["height"], 3 if compact else 9))
    max_windows, width = (4, 2) if compact else (10, 1.5)
    facade_edges = sorted((edge for edge in edges if edge.length >= 5), key=lambda edge: -edge.length)[:4]
    for edge in facade_edges:
        count = max(2, min(max_windows, floor(edge.length / 3.6)))
        half_width = min(0.36 / count, width / edge.length)
        for index in range(count):
            along = (index + 0.5) / count
            points = edge.strip(along - half_width, along + half_width, -0.18, 0.32, longitude_scale, outward)
            yield {"wall": wall, "windowAnchor": extrusion_anchor(points),
                   "geometry": polygon_geometry([model_point(point) for point in points]), "rows": rows, "color": color}


def architecture_models(buildings, compact):
    foundations, windows, wall_anchors = [], [], []
    for building in buildings:
        props = building["properties"]
        if not props["campus"] or props["height"] < 4:
            continue
        ring = building["geometry"]["coordinates"][0]
        longitude_scale = longitude_metres(ring[0][1])
        signed_area = sum(x * next_y - next_x * y for (x, y), (next_x, next_y) in zip(ring, ring[1:]))
        outward = -1 if signed_area > 0 else 1
        edges = list(perimeter_edges(ring, longitude_scale))
        wall = len(wall_anchors)
        wall_anchors.append(extrusion_anchor(ring[:-1]))
        foundations.extend(foundation_parts(edges, outward, longitude_scale, wall))
        windows.extend(window_columns(edges, outward, longitude_scale, wall, props, compact))

    # OpenStreetMap way 257800405 across Cheng Kung Lake.
    first, second = (120.9948653, 24.7934226), (120.9950781, 24.793557)
    bridge_scale = 101_060
    bridge_edge = next(perimeter_edges([first, second], bridge_scale))
    bridge = polygon_feature(bridge_edge.strip(0, 1, 1.4, -1.4, bridge_scale),
                             base=0.7, top=1.25, color="#ddd2bf")
    return {"bridge": bridge, "columns": windows, "foundations": foundations, "wallAnchors": wall_anchors}
