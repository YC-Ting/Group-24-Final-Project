import unittest

from services.campus_map.campus_places import distance_m, load_places, point_in_polygon
from services.campus_map.buildings import _campus_store
from services.campus_map.map_labels import select_map_labels


class MapLabelTests(unittest.TestCase):
    def test_delta_label_sits_on_a_bundled_3d_building(self):
        delta = next(place for place in load_places() if place["name"] == "台達館")
        matching = [
            building for building in _campus_store()["buildings"]
            if building["bbox"][0] <= delta["lon"] <= building["bbox"][2]
            and building["bbox"][1] <= delta["lat"] <= building["bbox"][3]
        ]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["h"], 27)

    def test_default_view_shows_key_places_without_overlap(self):
        labels = select_map_labels(load_places(), 24.793, 120.994, 500)
        buildings = _campus_store()["buildings"]
        names = {item["name"] for item in labels}
        self.assertIn("台達館", names)
        self.assertIn("總圖書館", names)
        self.assertEqual(next(item["display_name"] for item in labels if item["name"] == "總圖書館"), "圖書館")
        self.assertLessEqual(len(labels), 8)
        for index, first in enumerate(labels):
            self.assertTrue(any(
                point_in_polygon(first["lon"], first["lat"], building["polygon"])
                for building in buildings
                if building["bbox"][0] <= first["lon"] <= building["bbox"][2]
                and building["bbox"][1] <= first["lat"] <= building["bbox"][3]
            ), first["name"])
            for second in labels[index + 1:]:
                self.assertGreaterEqual(
                    distance_m(first["lat"], first["lon"], second["lat"], second["lon"]),
                    105,
                )
        self.assertEqual(select_map_labels(load_places(), 24.793, 120.994, 500, "關閉"), [])


if __name__ == "__main__":
    unittest.main()
