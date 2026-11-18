import unittest
import json
from pathlib import Path

from services.buildings import _campus_store
from services.campus_map_component import map_payload
from services.campus_places import load_places, point_in_polygon
from services.campus_scenery import load_scenery


class CampusMapComponentTests(unittest.TestCase):
    def test_campus_payload_keeps_3d_shapes_and_visible_names(self):
        buildings = _campus_store()["buildings"]
        data = map_payload(buildings, load_places())

        self.assertEqual(len(data["buildings"]["features"]), len(buildings))
        names = {place["name"]: place["display_name"] for place in data["labels"]}
        self.assertEqual(names["台達館"], "台達館")
        self.assertEqual(names["總圖書館"], "圖書館")
        delta = next(feature for feature in data["buildings"]["features"] if feature["properties"]["name"] == "台達館")
        self.assertGreater(delta["properties"]["height"], 0)
        self.assertEqual(delta["geometry"]["type"], "Polygon")
        outside = [feature for feature in data["buildings"]["features"] if not feature["properties"]["campus"]]
        self.assertTrue(outside)
        self.assertTrue(all(feature["properties"]["height"] == 0 for feature in outside))
        self.assertTrue(data["trees"])
        self.assertTrue(all(
            any(point_in_polygon(lon, lat, ring) for ring in data["boundary"])
            for lon, lat in data["trees"]
        ))

    def test_static_snapshot_matches_bundled_scenery(self):
        snapshot = json.loads((Path(__file__).parents[1] / "static" / "campus_map_data.json").read_text(encoding="utf-8"))
        scenery = load_scenery()
        self.assertEqual(snapshot["boundary"], scenery["boundary"])
        self.assertEqual(snapshot["trees"], scenery["trees"])
        self.assertEqual(len(snapshot["labels"]), len(map_payload(_campus_store()["buildings"], load_places())["labels"]))

    def test_maplibre_module_has_its_companion_worker(self):
        assets = Path(__file__).parents[1] / "static"
        self.assertTrue((assets / "maplibre-gl-6.19.0.mjs").is_file())
        self.assertTrue((assets / "maplibre-gl-worker.mjs").is_file())


if __name__ == "__main__":
    unittest.main()
