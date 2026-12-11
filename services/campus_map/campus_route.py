"""校園步行導航：在校園道路與步道（OpenStreetMap）上找最短路線。

道路資料隨地圖一起打包，不需要外部導航服務。OSM 的道路在路口共用同一個節點，
所以座標四捨五入後相同的點就是同一個路口；用 A* 演算法找出最短的步行路線。
"""

import heapq
import math
from functools import lru_cache

from services.campus_map.campus_render import campus_scene

WALK_METERS_PER_MINUTE = 75     # 一般步行約每小時 4.5 公里
FAR_FROM_ROAD_METERS = 150      # 起點離最近的道路超過這個距離，提醒使用者路線只是參考
CELL = 0.002                    # 找最近節點用的格子大小（約 200 公尺）


def meters(a, b):
    """兩個 (lon, lat) 點之間的距離（公尺）；校園範圍小，用平面近似就夠準。"""
    lat = math.radians((a[1] + b[1]) / 2)
    dx = (b[0] - a[0]) * 111_320 * math.cos(lat)
    dy = (b[1] - a[1]) * 110_540
    return math.hypot(dx, dy)


class RoadGraph:
    def __init__(self, lines):
        self.points = []            # 節點座標 (lon, lat)
        self.index = {}             # 四捨五入後的座標 -> 節點編號
        self.edges = []             # 每個節點的 [(鄰居, 距離)]
        for line in lines:
            ids = [self._node(point) for point in line]
            for a, b in zip(ids, ids[1:]):
                if a != b:
                    length = meters(self.points[a], self.points[b])
                    self.edges[a].append((b, length))
                    self.edges[b].append((a, length))
        self.usable = self._largest_component()
        self.grid = {}
        for node in self.usable:
            self.grid.setdefault(self._cell(self.points[node]), []).append(node)

    def _node(self, point):
        key = (round(point[0], 6), round(point[1], 6))
        if key not in self.index:
            self.index[key] = len(self.points)
            self.points.append(key)
            self.edges.append([])
        return self.index[key]

    def _largest_component(self):
        """只在最大的連通道路網上導航，避免起點落在一小段孤立的步道上而找不到路。"""
        seen, best = set(), set()
        for start in range(len(self.points)):
            if start in seen:
                continue
            component, stack = {start}, [start]
            while stack:
                for neighbour, _ in self.edges[stack.pop()]:
                    if neighbour not in component:
                        component.add(neighbour)
                        stack.append(neighbour)
            seen |= component
            if len(component) > len(best):
                best = component
        return best

    @staticmethod
    def _cell(point):
        return int(point[0] // CELL), int(point[1] // CELL)

    def nearest(self, point):
        """離 point 最近的道路節點與距離；由近到遠一圈圈擴大搜尋的格子。"""
        cx, cy = self._cell(point)
        best, best_distance = None, math.inf
        for radius in range(0, 40):
            for x in range(cx - radius, cx + radius + 1):
                for y in range(cy - radius, cy + radius + 1):
                    if max(abs(x - cx), abs(y - cy)) != radius:
                        continue
                    for node in self.grid.get((x, y), ()):
                        distance = meters(point, self.points[node])
                        if distance < best_distance:
                            best, best_distance = node, distance
            # 再多看一圈就保證找到的是最近的
            if best is not None and best_distance < radius * CELL * 100_000:
                break
        return best, best_distance

    def shortest(self, start, goal):
        """A*：以直線距離當估計值，回傳經過的節點與總長度。"""
        goal_point = self.points[goal]
        queue = [(0.0, 0.0, start)]
        cost = {start: 0.0}
        previous = {}
        while queue:
            _, so_far, node = heapq.heappop(queue)
            if node == goal:
                break
            if so_far > cost.get(node, math.inf):
                continue
            for neighbour, length in self.edges[node]:
                total = so_far + length
                if total < cost.get(neighbour, math.inf):
                    cost[neighbour] = total
                    previous[neighbour] = node
                    heapq.heappush(queue, (total + meters(self.points[neighbour], goal_point), total, neighbour))
        if goal not in cost:
            return None, math.inf
        nodes = [goal]
        while nodes[-1] != start:
            nodes.append(previous[nodes[-1]])
        return nodes[::-1], cost[goal]


@lru_cache(maxsize=1)
def street_graph():
    """只有車道（不含步道），給公車路線用。"""
    lines = [feature["geometry"]["coordinates"] for feature in campus_scene()["roads"]["features"]
             if feature["geometry"]["type"] == "LineString" and feature["properties"].get("class") == "street"]
    return RoadGraph(lines)


@lru_cache(maxsize=1)
def road_graph():
    lines = [feature["geometry"]["coordinates"] for feature in campus_scene()["roads"]["features"]
             if feature["geometry"]["type"] == "LineString"]
    return RoadGraph(lines)


def walking_route(origin, destination, graph=None):
    """origin、destination 是 (lon, lat)。回傳路線座標、距離（公尺）與步行分鐘數。

    起點與終點先接到最近的道路，路線頭尾補上這兩段直線。
    """
    graph = graph or road_graph()
    start, start_gap = graph.nearest(origin)
    goal, goal_gap = graph.nearest(destination)
    if start is None or goal is None:
        raise ValueError("附近沒有可以步行的道路資料。")
    nodes, length = graph.shortest(start, goal)
    if nodes is None:
        raise ValueError("找不到可以步行到達的路線。")
    path = [list(origin), *[list(graph.points[node]) for node in nodes], list(destination)]
    total = length + start_gap + goal_gap
    return {
        "path": [[round(lon, 6), round(lat, 6)] for lon, lat in path],
        "meters": round(total),
        "minutes": max(1, math.ceil(total / WALK_METERS_PER_MINUTE)),
        "far_from_road": start_gap > FAR_FROM_ROAD_METERS,
    }
