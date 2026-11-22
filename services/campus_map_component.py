"""MapLibre renderer for the fixed NTHU campus area."""

import base64
import json
from pathlib import Path

import streamlit as st

from services.campus_bus import campus_bus_paths, campus_bus_route_plan, load_campus_bus
from services.campus_places import point_in_polygon
from services.campus_scenery import load_scenery
from services.i18n import messages
from services.map_labels import DISPLAY_NAMES, PRIORITY


_ASSETS = Path(__file__).parent
_STATIC = _ASSETS.parent / "static"
_MAP_DATA = (_STATIC / "campus_map_data.json").read_text(encoding="utf-8")
_MAP_JS = (
    "const CAMPUS_MAP_DATA = " + _MAP_DATA + ";\n"
    + "const CAMPUS_BUS_ROUTES = "
    + json.dumps(campus_bus_route_plan(load_campus_bus(), campus_bus_paths()), ensure_ascii=False,
                 separators=(",", ":")) + ";\n"
    + "const CAMPUS_SPORTS_GROUND = "
    + (_ASSETS.parent / "data" / "campus_sports_ground.geojson").read_text(encoding="utf-8") + ";\n"
    + "const NTHU_EMBLEM_URL = \"data:image/jpeg;base64,"
    + base64.b64encode((_STATIC / "nthu-emblem.jpg").read_bytes()).decode("ascii") + "\";\n"
    + (_ASSETS / "campus_map.js").read_text(encoding="utf-8")
)
_MAP = st.components.v2.component(
    "nthu_campus_map",
    html=(
        '<div class="campus-map-root"><div class="campus-map is-loading"></div>'
        '<div class="campus-preview"><canvas role="img" aria-label="清華大學校本部平面地圖"></canvas>'
        '<div class="campus-preview-people"></div>'
        '<div class="transport-preview-card" hidden></div>'
        '<div class="campus-preview-status" role="status">2D 校園地圖 · 3D 載入中</div>'
        '<a class="campus-preview-credit" href="https://www.openstreetmap.org/copyright" '
        'target="_blank" rel="noopener noreferrer">© OpenStreetMap</a></div>'
        '<div class="campus-location-control">'
        '<div class="campus-location-status" role="status" hidden></div>'
        '<button class="campus-locate" type="button" aria-label="定位到我的位置" title="定位到我的位置">⌖</button>'
        '</div></div>'
    ),
    css=(_STATIC / "maplibre-gl-6.19.0.css").read_text(encoding="utf-8")
        + (_ASSETS / "campus_map.css").read_text(encoding="utf-8"),
    js=_MAP_JS,
)


def map_payload(buildings: list[dict], places: list[dict], scenery: dict | None = None) -> dict:
    """Build the static map snapshot served once to each browser."""
    scenery = scenery or load_scenery()
    boundary = scenery["boundary"]

    def inside_campus(lon: float, lat: float) -> bool:
        return any(point_in_polygon(lon, lat, ring) for ring in boundary)

    named = []
    for place in places:
        if place["kind"] not in ("building", "library", "dorm"):
            continue
        if not inside_campus(place["lon"], place["lat"]):
            continue
        name = place["name"]
        display_name = DISPLAY_NAMES.get(name, name)
        if len(display_name) > 8:
            display_name = display_name[:7] + "…"
        named.append({
            "name": name,
            "display_name": display_name,
            "kind": place["kind"],
            "lon": place["lon"],
            "lat": place["lat"],
            "priority": PRIORITY.get(name, 0) + (6 if place["kind"] == "library" else 0),
        })

    # Match names to buildings once. Labels remain independent of
    # this match, so incomplete OSM outlines cannot make a name disappear.
    names_by_building = {}
    kinds_by_building = {}
    for place in named:
        for index, building in enumerate(buildings):
            west, south, east, north = building["bbox"]
            if west <= place["lon"] <= east and south <= place["lat"] <= north:
                if point_in_polygon(place["lon"], place["lat"], building["polygon"]):
                    names_by_building[index] = place["name"]
                    kinds_by_building[index] = place["kind"]
                    break

    features = []
    for index, building in enumerate(buildings):
        west, south, east, north = building["bbox"]
        is_campus = inside_campus((west + east) / 2, (south + north) / 2)
        kind = kinds_by_building.get(index)
        color = (
            "#d8ddd4" if not is_campus else
            "#aabcb8" if kind == "library" else
            "#eee9dc" if index in names_by_building else
            "#e5e3d7"
        )
        features.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [building["polygon"]]},
            "properties": {
                "name": names_by_building.get(index, "校園建築"),
                "occupants": "無人",
                "campus": is_campus,
                "bbox": building["bbox"],
                "height": max(6, building["h"]) if is_campus else 0,
                "color": color,
                "roof_color": "#647c80" if kind == "library" else "#d9d8cb",
            },
        })
    return {
        "buildings": {"type": "FeatureCollection", "features": features},
        "labels": named,
        "ground": scenery["ground"],
        "roads": scenery["roads"],
        "trees": scenery["trees"],
        "boundary": boundary,
    }


def render_campus_map(data: dict):
    return _MAP(
        key="campus_maplibre",
        data={**data, "messages": messages()},
        width="stretch",
        height="stretch",
        on_friend_change=lambda: None,
    )
