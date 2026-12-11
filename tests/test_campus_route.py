"""App 內步行導航：在道路網上找最短路線。"""

import unittest

from services.campus_map.campus_route import RoadGraph, meters, walking_route


class RouteTests(unittest.TestCase):
    # 一個「口」字形的小路網，加一條孤立的小步道
    LINES = [
        [[121.000, 24.790], [121.001, 24.790], [121.002, 24.790]],
        [[121.002, 24.790], [121.002, 24.791]],
        [[121.000, 24.790], [121.000, 24.791], [121.002, 24.791]],
        [[121.010, 24.800], [121.0101, 24.800]],
    ]

    def test_takes_the_shorter_side_and_adds_walking_time(self):
        graph = RoadGraph(self.LINES)
        route = walking_route((121.0021, 24.7911), (121.0001, 24.7899), graph)
        self.assertEqual(route["path"][0], [121.0021, 24.7911])
        self.assertEqual(route["path"][-1], [121.0001, 24.7899])
        self.assertGreater(route["meters"], 200)
        self.assertGreaterEqual(route["minutes"], 1)
        self.assertFalse(route["far_from_road"])

    def test_ignores_isolated_paths_and_flags_far_starts(self):
        graph = RoadGraph(self.LINES)
        self.assertNotIn(graph.index[(121.01, 24.8)], graph.usable)
        route = walking_route((121.0101, 24.8001), (121.000, 24.790), graph)
        self.assertTrue(route["far_from_road"])

    def test_real_campus_route_is_reasonable(self):
        north_gate, tsmc = (120.99642, 24.79585), (120.98845, 24.78714)
        route = walking_route(north_gate, tsmc)
        straight = meters(north_gate, tsmc)
        self.assertGreater(route["meters"], straight)
        self.assertLess(route["meters"], straight * 2)


if __name__ == "__main__":
    unittest.main()
