"""YouBike、市區公車與 TDX 認證的測試；所有網路請求都用假的回應取代。"""

import os
import unittest
from unittest.mock import MagicMock, patch

import requests

from services import TDX_request, city_bus, ubike


def response(payload):
    reply = MagicMock()
    reply.json.return_value = payload
    reply.raise_for_status.return_value = None
    return reply


class YouBikeFeedTests(unittest.TestCase):
    def feed_row(self, number, status=1, rent=5, empty=7):
        return {"station_no": number, "name_tw": "清華大學" + number, "lat": "24.79", "lng": "120.99",
                "available_spaces": rent, "empty_spaces": empty, "parking_spaces": 40,
                "available_spaces_detail": {"eyb": 2}, "time": "2026-11-24 10:00:00", "status": status}

    def test_official_feed_keeps_only_open_campus_stations(self):
        rows = [self.feed_row("500401008"), self.feed_row("500401016", status=0), self.feed_row("999")]
        with patch.object(ubike.requests, "get", return_value=response(rows)):
            stations = ubike.get_nthu_stations()
        self.assertEqual([s["station_no"] for s in stations], ["500401008"])
        station = stations[0]
        self.assertEqual((station["can_rent"], station["can_return"], station["electric"]), (5, 7, 2))
        self.assertEqual((station["lat"], station["source"]), (24.79, "YouBike"))

    def test_falls_back_to_tdx_when_the_feed_fails(self):
        tdx = [{"station_no": "500401004", "name": "清華大學(小吃部)"}]
        with patch.object(ubike.requests, "get", side_effect=requests.ConnectionError()), \
             patch.object(ubike, "_tdx_stations", return_value=tdx):
            self.assertEqual(ubike.get_nthu_stations(), [{**tdx[0], "source": "TDX"}])

    def test_falls_back_to_tdx_when_the_feed_has_no_campus_station(self):
        with patch.object(ubike.requests, "get", return_value=response([self.feed_row("999")])), \
             patch.object(ubike, "_tdx_stations", return_value=[]):
            self.assertEqual(ubike.get_nthu_stations(), [])

    def test_clean_name_strips_the_system_prefix(self):
        self.assertEqual(ubike._clean_name("YouBike2.0_清華大學(北校門)"), "清華大學(北校門)")
        self.assertEqual(ubike._clean_name("清華大學"), "清華大學")


class YouBikeTdxTests(unittest.TestCase):
    def test_joins_station_and_availability_by_uid(self):
        stations = [
            {"StationUID": "HSZ500401016", "StationID": "500401016", "BikesCapacity": 40,
             "StationName": {"Zh_tw": "YouBike2.0_清華大學(台達館)"},
             "StationPosition": {"PositionLat": 24.795, "PositionLon": 120.992}},
            {"StationUID": "HSZ500401004", "StationID": "500401004", "BikesCapacity": 50,
             "StationName": {"Zh_tw": "YouBike2.0_清華大學(小吃部)"},
             "StationPosition": {"PositionLat": 24.793, "PositionLon": 120.993}},
            {"StationUID": "HSZ999", "StationID": "999", "BikesCapacity": 10,
             "StationName": {"Zh_tw": "YouBike2.0_別的站"}, "StationPosition": {"PositionLat": 0, "PositionLon": 0}},
        ]
        availability = [
            {"StationUID": "HSZ500401016", "AvailableRentBikes": 3, "AvailableReturnBikes": 37,
             "UpdateTime": "2026-11-24T10:00:00+08:00", "AvailableRentBikesDetail": {"ElectricBikes": 1}},
            {"StationUID": "HSZ999", "AvailableRentBikes": 1, "AvailableReturnBikes": 9,
             "UpdateTime": "2026-11-24T10:00:00+08:00"},
        ]
        with patch.object(ubike, "get_token", return_value="token"), \
             patch.object(ubike, "_fetch", side_effect=[stations, availability]):
            rows = ubike._tdx_stations()
        # 小吃部沒有即時資料、別的站不在校內，都不列出
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "清華大學(台達館)")
        self.assertEqual(rows[0]["updated_at"], "2026-11-24 10:00:00")
        self.assertEqual((rows[0]["can_rent"], rows[0]["electric"]), (3, 1))

    def test_errors_return_an_empty_list(self):
        with patch.object(ubike, "get_token", side_effect=RuntimeError("no key")):
            self.assertEqual(ubike._tdx_stations(), [])


class CampusBikeCacheTests(unittest.TestCase):
    def setUp(self):
        self.saved = (ubike._pending, ubike._live, ubike._expires)
        ubike._pending, ubike._live, ubike._expires = None, {}, 0

    def tearDown(self):
        ubike._pending, ubike._live, ubike._expires = self.saved

    def test_live_counts_are_merged_into_the_offline_station_list(self):
        live = [{"station_no": "500401008", "can_rent": 4, "can_return": 6, "updated_at": "now"}]
        with patch.object(ubike, "get_nthu_stations", return_value=live) as fetch:
            rows = ubike.campus_bike_stations(wait_seconds=5)
            again = ubike.campus_bike_stations(wait_seconds=5)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(len(rows), len(ubike.NTHU_STATIONS))
        north = next(row for row in rows if row["station_no"] == "500401008")
        self.assertEqual((north["can_rent"], north["can_return"]), (4, 6))
        other = next(row for row in rows if row["station_no"] == "500401004")
        self.assertIsNone(other["can_rent"])
        self.assertEqual(rows, again)

    def test_failed_refresh_still_returns_station_locations(self):
        with patch.object(ubike, "get_nthu_stations", side_effect=RuntimeError("down")):
            rows = ubike.campus_bike_stations(wait_seconds=5)
        self.assertEqual([row["station_no"] for row in rows], [row[0] for row in ubike.NTHU_STATIONS])
        self.assertTrue(all(row["can_rent"] is None for row in rows))


class CityBusTests(unittest.TestCase):
    config = {"city": "Hsinchu", "stop_name": "清華大學",
              "destinations": {"火車站": [{"route": "182", "direction": 0}, {"route": "2", "direction": 1}],
                               "竹北": [{"route": "182", "direction": 1}]}}

    def test_wait_text_follows_stop_status_and_estimate(self):
        self.assertEqual(city_bus._format_wait({"StopStatus": 3}), ("末班車已過", None))
        self.assertEqual(city_bus._format_wait({"StopStatus": 0}), ("無班次資訊", None))
        self.assertEqual(city_bus._format_wait({"StopStatus": 0, "EstimateTime": 30}), ("即將進站", 0))
        self.assertEqual(city_bus._format_wait({"StopStatus": 0, "EstimateTime": 430}), ("7 分鐘後", 7))

    def test_arrivals_are_split_by_direction_and_keep_the_soonest_bus(self):
        data = [
            {"RouteName": {"Zh_tw": "182"}, "Direction": 0, "StopStatus": 0, "EstimateTime": 900, "PlateNumb": "-1"},
            {"RouteName": {"Zh_tw": "182"}, "Direction": 0, "StopStatus": 0, "EstimateTime": 300, "PlateNumb": "KKA-001"},
            {"RouteName": {"Zh_tw": "182"}, "Direction": 1, "StopStatus": 1},
            {"RouteName": {"Zh_tw": "2"}, "Direction": 1, "StopStatus": 0, "EstimateTime": 120, "IsLastBus": True},
            {"RouteName": {"Zh_tw": "2"}, "Direction": 0, "StopStatus": 0, "EstimateTime": 60},
        ]
        with patch.object(city_bus, "get_token", return_value="token"), \
             patch.object(city_bus.requests, "get", return_value=response(data)) as get:
            result = city_bus.get_arrivals(self.config)
        query = get.call_args.kwargs["params"]["$filter"]
        self.assertIn("StopName/Zh_tw eq '清華大學'", query)
        self.assertIn("RouteName/Zh_tw eq '182'", query)
        self.assertEqual([(b["route"], b["minutes"]) for b in result["火車站"]], [("2", 2), ("182", 5)])
        self.assertEqual(result["火車站"][1]["plate"], "KKA-001")
        self.assertTrue(result["火車站"][0]["is_last"])
        self.assertEqual(result["竹北"], [{"route": "182", "text": "尚未發車", "minutes": None,
                                          "plate": None, "is_last": False, "status": 1}])

    def test_known_minutes_beat_unknown_for_the_same_route(self):
        data = [{"RouteName": {"Zh_tw": "182"}, "Direction": 1, "StopStatus": 1},
                {"RouteName": {"Zh_tw": "182"}, "Direction": 1, "StopStatus": 0, "EstimateTime": 600}]
        with patch.object(city_bus, "get_token", return_value="token"), \
             patch.object(city_bus.requests, "get", return_value=response(data)):
            self.assertEqual(city_bus.get_arrivals(self.config)["竹北"][0]["minutes"], 10)

    def test_intercity_routes_use_their_own_endpoint_and_fail_separately(self):
        config = {**self.config, "destinations": {"火車站": [
            {"route": "182", "direction": 0}, {"route": "5608", "direction": 1, "intercity": True}]}}
        bus = lambda route, direction: response([{"RouteName": {"Zh_tw": route}, "Direction": direction,
                                                  "StopStatus": 0, "EstimateTime": 300}])
        with patch.object(city_bus, "get_token", return_value="token"), \
             patch.object(city_bus.requests, "get", side_effect=[bus("182", 0), bus("5608", 1)]) as get:
            result = city_bus.get_arrivals(config)
        self.assertEqual({row["route"] for row in result["火車站"]}, {"182", "5608"})
        city, intercity = get.call_args_list
        self.assertTrue(city.args[0].endswith("/City/Hsinchu"))
        self.assertNotIn("5608", city.kwargs["params"]["$filter"])
        self.assertTrue(intercity.args[0].endswith("/InterCity"))
        # 公路客運查不到時，市區公車照常顯示
        with patch.object(city_bus, "get_token", return_value="token"), \
             patch.object(city_bus.requests, "get", side_effect=[bus("182", 0), requests.Timeout()]):
            self.assertEqual([row["route"] for row in city_bus.get_arrivals(config)["火車站"]], ["182"])

    def test_failures_return_an_empty_dict(self):
        with patch.object(city_bus, "get_token", side_effect=RuntimeError("no key")):
            self.assertEqual(city_bus.get_arrivals(self.config), {})
        with patch.object(city_bus, "get_token", return_value="token"), \
             patch.object(city_bus.requests, "get", side_effect=requests.Timeout()):
            self.assertEqual(city_bus.get_arrivals(self.config), {})

    def test_bundled_config_has_destinations(self):
        config = city_bus.load_config()
        self.assertIsNotNone(config)
        self.assertTrue(config["destinations"])
        for entries in config["destinations"].values():
            for entry in entries:
                self.assertIn("route", entry)
                self.assertIn("direction", entry)


class TdxTokenTests(unittest.TestCase):
    def setUp(self):
        self.saved = (TDX_request._token, TDX_request._expires)
        TDX_request._token, TDX_request._expires = None, 0

    def tearDown(self):
        TDX_request._token, TDX_request._expires = self.saved

    def test_environment_credentials_take_priority(self):
        with patch.dict(os.environ, {"TDX_CLIENT_ID": "id", "TDX_CLIENT_SECRET": "secret"}):
            self.assertEqual(TDX_request._credentials(), ("id", "secret"))

    def test_token_is_cached_until_it_expires(self):
        with patch.object(TDX_request, "_get_token",
                          side_effect=[{"access_token": "a", "expires_in": 3600}, {"access_token": "b"}]) as fetch:
            self.assertEqual(TDX_request.get_token(), "a")
            self.assertEqual(TDX_request.get_token(), "a")
            self.assertEqual(fetch.call_count, 1)
            TDX_request._expires = 0
            self.assertEqual(TDX_request.get_token(), "b")

    def test_token_request_sends_client_credentials(self):
        with patch.object(TDX_request, "_credentials", return_value=("id", "secret")), \
             patch.object(TDX_request.requests, "post", return_value=response({"access_token": "t"})) as post:
            self.assertEqual(TDX_request._get_token(), {"access_token": "t"})
        self.assertEqual(post.call_args.kwargs["data"],
                         {"grant_type": "client_credentials", "client_id": "id", "client_secret": "secret"})


if __name__ == "__main__":
    unittest.main()
