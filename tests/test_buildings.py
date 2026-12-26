import threading
import time
import unittest
from unittest.mock import patch

from services.campus_map import buildings


class BuildingLoadingTests(unittest.TestCase):
    def test_bundled_campus_buildings_load_without_network(self):
        with patch.object(buildings, "fetch_osm_buildings") as fetch:
            start = time.perf_counter()
            rows, status = buildings.get_buildings(24.793, 120.994, 500)
        self.assertEqual(status, "local")
        self.assertGreater(len(rows), 0)
        self.assertLess(time.perf_counter() - start, 0.1)
        fetch.assert_not_called()

    def test_remote_lookup_does_not_block_or_duplicate_requests(self):
        started = threading.Event()
        release = threading.Event()
        sample = [{"bbox": [120.999, 24.999, 121.001, 25.001], "polygon": [], "h": 10}]

        def slow_fetch(_bbox):
            started.set()
            release.wait(2)
            return sample

        with patch.object(buildings, "fetch_osm_buildings", side_effect=slow_fetch) as fetch:
            with buildings._lock:
                buildings._remote_cache.clear()
            start = time.perf_counter()
            self.assertEqual(buildings.get_buildings(25.0, 121.0, 200)[1], "loading")
            self.assertLess(time.perf_counter() - start, 0.1)
            self.assertTrue(started.wait(1))
            self.assertEqual(buildings.get_buildings(25.0, 121.0, 200)[1], "loading")
            self.assertEqual(fetch.call_count, 1)
            release.set()
            for _ in range(50):
                rows, status = buildings.get_buildings(25.0, 121.0, 200)
                if status == "cached":
                    break
                time.sleep(0.01)
            self.assertEqual(status, "cached")
            self.assertEqual(rows, sample)
        with buildings._lock:
            buildings._remote_cache.clear()


if __name__ == "__main__":
    unittest.main()
