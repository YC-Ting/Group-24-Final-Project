"""Refresh the browser's offline map snapshot after updating OSM data files."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.campus_map.buildings import _campus_store
from services.campus_map.campus_map_component import map_payload
from services.campus_map.campus_places import load_places


OUTPUT = Path(__file__).resolve().parents[1] / "static" / "campus_map_data.json"


if __name__ == "__main__":
    data = map_payload(_campus_store()["buildings"], load_places())
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    inside = sum(feature["properties"]["campus"] for feature in data["buildings"]["features"])
    print(f"Saved {inside} 3D campus buildings, {len(data['buildings']['features']) - inside} flat buildings, "
          f"{len(data['labels'])} names and {len(data['trees'])} trees to {OUTPUT}")
