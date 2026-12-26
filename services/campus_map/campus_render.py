"""Assemble the shared campus map scene and its MapLibre layer specifications."""

import json
from functools import lru_cache
from pathlib import Path

from services.campus_map.campus_geometry import (
    CONSTRUCTION_NAME, architecture_models, building_models, construction_model,
    feature_collection, polygon_feature, tree_models,
)
from services.campus_map.campus_places import point_in_polygon


ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "static"
DATA = ROOT / "data"
MATERIAL_COLORS = {
    "campus": "#eceee0", "open": "#e2e9d3", "wood": "#b3cdb2", "grass": "#d2e2c2", "water": "#b5d8d4",
}
SPORTS_COLORS = {"infield": "#c6d3a6", "pitch": "#a9c597", "track": "#d3a796", "lanes": "#fbf4e6"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_filter(key, value, operator="=="):
    return [operator, ["get", key], value]


def zoom_value(zoom_low, width_low, zoom_high, width_high):
    return ["interpolate", ["linear"], ["zoom"], zoom_low, width_low, zoom_high, width_high]


def layer(layer_id, kind, source, paint, **options):
    return {"id": layer_id, "type": kind, "source": source, "paint": paint, **options}


def fill_layer(layer_id, source, color, **options):
    opacity = options.pop("opacity", None)
    outline = options.pop("outline", None)
    paint = {"fill-color": color}
    if opacity is not None:
        paint["fill-opacity"] = opacity
    if outline is not None:
        paint["fill-outline-color"] = outline
    return layer(layer_id, "fill", source, paint, **options)


def line_layer(layer_id, source, color, width, **options):
    opacity = options.pop("opacity", None)
    paint = {"line-color": color, "line-width": width}
    if opacity is not None:
        paint["line-opacity"] = opacity
    return layer(layer_id, "line", source, paint, **options)


def extrusion_layer(layer_id, source, height="top", **options):
    return layer(layer_id, "fill-extrusion", source, {
        "fill-extrusion-color": ["get", "color"],
        "fill-extrusion-base": ["get", "base"],
        "fill-extrusion-height": ["get", height],
    }, **options)


def scenery_layers():
    """Order local overlays above the chosen street style and below the buildings."""
    ground = "campus-ground"
    roads = "campus-roads"
    sports = "campus-sports-ground"
    is_water = source_filter("kind", "water")
    street = source_filter("class", "street")
    terrain_colors = ["match", ["get", "kind"], "wood", MATERIAL_COLORS["wood"],
                      "grass", MATERIAL_COLORS["grass"], MATERIAL_COLORS["open"]]
    return [
        fill_layer("campus-floor", "campus-boundary", MATERIAL_COLORS["campus"], opacity=0.95),
        fill_layer("campus-landscape", ground, terrain_colors, opacity=0.86,
                   filter=source_filter("kind", "water", "!=")),
        fill_layer("campus-water", ground, MATERIAL_COLORS["water"], filter=is_water),
        line_layer("campus-shoreline", ground, "#e8e1cf", zoom_value(15, 1, 18, 3), filter=is_water),
        line_layer("campus-street-casing", roads, "#d6d4c6", zoom_value(14, 2, 18, 10), filter=street),
        line_layer("campus-streets", roads, "#f8f6ef", zoom_value(14, 1, 18, 8), filter=street),
        line_layer("campus-walkways", roads, "#efe7d6", zoom_value(14, 0.6, 18, 3),
                   filter=source_filter("class", "path"), opacity=0.9),
        *(fill_layer(f"campus-sports-{kind}", sports, SPORTS_COLORS[kind],
                     outline="#e8efda" if kind == "pitch" else SPORTS_COLORS[kind],
                     filter=source_filter("kind", kind)) for kind in ("infield", "pitch", "track")),
        line_layer("campus-sports-lanes", sports, SPORTS_COLORS["lanes"], zoom_value(15.5, 0.55, 18, 1.25),
                   opacity=0.82, minzoom=15.5, filter=source_filter("kind", "lanes")),
    ]


def surroundings_layers():
    source = "campus-surroundings"
    rounded = {"line-join": "round", "line-cap": "round"}
    return [
        fill_layer("surrounding-parks", source, ["match", ["get", "kind"], "water", "#bcd8d4", "#d3e0c6"],
                   filter=source_filter("kind", ["literal", ["water", "green"]], "in")),
        line_layer("surrounding-road-casing", source, "#dcd6c8", zoom_value(13, 1.3, 17, 5), layout=rounded,
                   filter=source_filter("kind", ["literal", ["main", "local"]], "in")),
        line_layer("surrounding-streets", source, ["match", ["get", "kind"], "main", "#f9f3e4",
                                                 "stream", "#b3d1cd", "#fbfaf4"],
                   zoom_value(13, 0.6, 17, ["match", ["get", "kind"], "main", 4.1, "local", 3.2, 1.5]),
                   layout=rounded, filter=source_filter("kind", ["literal", ["main", "local", "path", "stream"]], "in")),
    ]


def building_layers():
    source = "campus-buildings"
    color = ["get", "color"]
    campus = source_filter("campus", True)
    height = ["get", "height"]
    return [
        fill_layer("campus-buildings-flat", source, color, outline="#c9cfc1", opacity=0.85,
                   filter=source_filter("campus", False)),
        fill_layer("campus-building-footprints", source, "#d7d9cb", outline="#c3c6b5", opacity=0.82, filter=campus),
        layer("campus-buildings-3d", "fill-extrusion", source, {
            "fill-extrusion-color": color, "fill-extrusion-height": height, "fill-extrusion-base": 0,
            "fill-extrusion-opacity": 1, "fill-extrusion-vertical-gradient": False,
        }, filter=campus),
        layer("campus-building-roofs", "fill-extrusion", source, {
            "fill-extrusion-color": ["get", "roof_color"], "fill-extrusion-base": height,
            "fill-extrusion-height": ["+", height, 1.1], "fill-extrusion-opacity": 1,
        }, filter=campus),
    ]


def tree_layers():
    layers = []
    for tier in ("trunk", "lower", "upper"):
        tree = extrusion_layer(f"campus-trees-{tier}", "campus-trees", "height",
                               minzoom=15.4, filter=source_filter("tier", tier))
        tree["paint"].update({"fill-extrusion-opacity": 1, "fill-extrusion-vertical-gradient": True})
        layers.append(tree)
    return layers


@lru_cache(maxsize=1)
def campus_scene():
    """Enrich the bundled map snapshot once per process, for both renderers."""
    snapshot = read_json(STATIC / "campus_map_data.json")
    raw_buildings = snapshot["buildings"]["features"]
    construction = next(([place["lon"], place["lat"]] for place in snapshot["labels"]
                         if place["name"] == CONSTRUCTION_NAME), None)
    # OSM relation 3927538 adds the lake's surveyed shore and two island holes.
    ground = feature_collection([*snapshot["ground"]["features"], read_json(DATA / "cheng_kung_lake.geojson")])
    boundary = feature_collection(polygon_feature(ring[:-1]) for ring in snapshot["boundary"])
    return {
        "buildings": feature_collection(building_models(raw_buildings)),
        "labels": snapshot["labels"],
        "ground": ground,
        "roads": snapshot["roads"],
        "boundary": boundary,
        "sports": read_json(DATA / "campus_sports_ground.geojson"),
        "trees": snapshot["trees"],
        "construction": construction_model(raw_buildings, construction),
        "construction_position": construction,
        "construction_name": CONSTRUCTION_NAME,
        "layers": {
            "scenery": scenery_layers(),
            "surroundings": surroundings_layers(),
            "buildings": building_layers(),
            "trees": tree_layers(),
            "construction": extrusion_layer("campus-construction", "campus-construction"),
        },
        "preview": {"ground": MATERIAL_COLORS, "sports": SPORTS_COLORS},
    }


@lru_cache(maxsize=2)
def map_details(compact):
    scene = campus_scene()
    return {
        "trees": feature_collection(tree_models(scene["trees"])),
        "architecture": architecture_models(scene["buildings"]["features"], compact),
    }


def building_at(lon, lat):
    for index, feature in enumerate(campus_scene()["buildings"]["features"]):
        west, south, east, north = feature["properties"]["bbox"]
        if west <= lon <= east and south <= lat <= north:
            if point_in_polygon(lon, lat, feature["geometry"]["coordinates"][0]):
                return index
    return None
