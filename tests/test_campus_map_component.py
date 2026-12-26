import unittest
import json
from pathlib import Path

from services.campus_map.buildings import _campus_store
from services.campus_map.campus_map_component import map_payload
from services.campus_map.campus_places import load_places, point_in_polygon
from services.campus_map.campus_render import building_at, campus_scene, map_details
from services.campus_map.campus_scenery import load_scenery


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

    def test_render_scene_uses_the_same_footprints_for_occupancy_and_styles(self):
        scene = campus_scene()
        buildings = scene["buildings"]["features"]
        library = [item for item in buildings if item["properties"]["name"] == "總圖書館"]
        self.assertEqual([item["properties"]["height"] for item in library], [16, 12, 28])
        square = next(item for item in buildings if item["properties"]["name"] == "台達館")
        ring = square["geometry"]["coordinates"][0][:-1]
        lon, lat = (sum(axis) / len(ring) for axis in zip(*ring))
        self.assertEqual(buildings[building_at(lon, lat)]["properties"]["name"], "台達館")
        self.assertIsNone(building_at(0, 0))
        self.assertFalse(any(item["properties"]["name"] == "大禮堂" for item in buildings))
        self.assertEqual(scene["construction"]["features"][0]["properties"]["top"], 0.2)
        lake = scene["ground"]["features"][-1]
        self.assertEqual(len(lake["geometry"]["coordinates"]), 3)
        self.assertEqual(lake["properties"]["kind"], "water")

    def test_mobile_geometry_reduces_windows_without_losing_the_tree_canopies_or_bridge(self):
        mobile = map_details(True)
        desktop = map_details(False)
        self.assertEqual(mobile["trees"], desktop["trees"])
        self.assertEqual(len(mobile["trees"]["features"]), 3 * len(campus_scene()["trees"]))
        compact, full = mobile["architecture"], desktop["architecture"]
        self.assertEqual(compact["bridge"], full["bridge"])
        self.assertEqual(compact["foundations"], full["foundations"])
        self.assertEqual(compact["wallAnchors"], full["wallAnchors"])
        self.assertTrue(compact["columns"])
        self.assertLess(len(compact["columns"]), len(full["columns"]))
        for column in compact["columns"]:
            self.assertLess(column["wall"], len(compact["wallAnchors"]))
            self.assertLessEqual(len(column["rows"]), 3)
            ring, = column["geometry"]["coordinates"]
            self.assertEqual(ring[0], ring[-1])
            self.assertTrue(all(row["base"] < row["top"] for row in column["rows"]))


if __name__ == "__main__":
    unittest.main()
