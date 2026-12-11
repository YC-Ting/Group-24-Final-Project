"""市區公車時刻表：下一班、末班已走、建議下車站與轉乘，以及沒有即時資料時的補位。"""

import unittest
from datetime import datetime, timedelta, timezone

from services.commute.city_bus import city_board, city_guides, city_timetables
from services.commute.city_bus_schedule import next_departure, route_guide, todays_times, transfer_guide

TW = timezone(timedelta(hours=8))
THURSDAY = datetime(2026, 12, 10, 14, 30, tzinfo=TW)
DATA = {
    "routes": [
        {"route": "182", "subroute": "182", "direction": 1, "trips": [
            {"days": "1111111", "at": "07:00", "stops": {"火車站": "07:10", "東門市場": "07:12"}},
            {"days": "1111111", "at": "15:00", "stops": {"火車站": "15:09", "東門市場": "15:11"}},
            {"days": "0000011", "at": "16:00", "stops": {"火車站": "16:10"}},
        ]},
        {"route": "先導公車", "subroute": "先導公車", "direction": 1, "trips": [
            {"days": "1111111", "at": "08:00", "stops": {"新竹火車站(中正路)": "08:08"}},
        ]},
    ],
    "transfer": {"route": "綠線", "from": "東門市場", "to": "巨城購物中心", "schedules": [
        {"subroute": "綠線", "direction": 1, "trips": [
            {"days": "1111111", "at": "15:20", "stops": {"巨城購物中心": "15:23"}},
            {"days": "1111111", "at": "13:00", "stops": {"巨城購物中心": "13:03"}},
        ]},
    ]},
}
CONFIG = {
    "destinations": {"往新竹火車站": [{"route": "182", "direction": 1}, {"route": "先導公車", "direction": 1}],
                     "往巨城": [{"route": "182", "direction": 1}]},
    "guides": {"往新竹火車站": {"alight": ["新竹火車站(中正路)", "火車站"]},
               "往巨城": {"alight": ["東門市場"], "transfer": True}},
}


class ScheduleTests(unittest.TestCase):
    def test_next_departure_and_service_days(self):
        self.assertEqual(next_departure("182", 1, THURSDAY, DATA), {"time": "15:00", "minutes": 30})
        # 週四沒有 16:00 那班（只有週六日）
        self.assertEqual(todays_times("182", 1, THURSDAY, DATA), ["07:00", "15:00"])
        self.assertIsNone(next_departure("182", 1, THURSDAY.replace(hour=21), DATA))

    def test_route_guide_picks_the_first_stop_the_route_serves(self):
        self.assertEqual(route_guide("182", 1, ["新竹火車站(中正路)", "火車站"], DATA),
                         {"route": "182", "direction": 1, "alight": "火車站", "minutes": 10})
        self.assertEqual(route_guide("先導公車", 1, ["新竹火車站(中正路)", "火車站"], DATA)["alight"], "新竹火車站(中正路)")
        self.assertIsNone(route_guide("182", 1, ["高鐵新竹站"], DATA))

    def test_transfer_to_big_city_lists_only_later_buses(self):
        guide = transfer_guide(THURSDAY, DATA)
        self.assertEqual((guide["route"], guide["minutes"], guide["next"]), ("綠線", 3, ["15:20"]))


class BoardTests(unittest.TestCase):
    def test_without_live_data_the_timetable_fills_in(self):
        board = city_board(CONFIG, THURSDAY, arrivals={}, data=DATA)
        rows = {row["route"]: row for row in board["往新竹火車站"]}
        self.assertEqual(rows["182"]["next_time"], "15:00")
        # 先導公車今天最後一班 08:00 已經開走
        self.assertTrue(rows["先導公車"]["last_gone"])
        self.assertEqual([row["route"] for row in board["往新竹火車站"]], ["182", "先導公車"])

    def test_not_yet_departed_shows_next_time_and_live_eta_wins(self):
        live = {"往新竹火車站": [{"route": "182", "text": "尚未發車", "minutes": None, "plate": None,
                                  "is_last": False, "status": 1},
                                 {"route": "先導公車", "text": "5 分鐘後", "minutes": 5, "plate": None,
                                  "is_last": False, "status": 0}]}
        rows = {row["route"]: row for row in city_board(CONFIG, THURSDAY, arrivals=live, data=DATA)["往新竹火車站"]}
        self.assertEqual(rows["182"]["next_time"], "15:00")
        self.assertEqual(rows["先導公車"]["minutes"], 5)
        self.assertNotIn("next_time", rows["先導公車"])

    def test_no_service_today_is_not_called_last_bus(self):
        sunday_only = {"routes": [{"route": "182", "subroute": "182", "direction": 1,
                                   "trips": [{"days": "0000001", "at": "09:00", "stops": {}}]}], "transfer": {}}
        row = city_board(CONFIG, THURSDAY, arrivals={}, data=sunday_only)["往新竹火車站"][0]
        self.assertNotIn("last_gone", row)
        self.assertEqual(row["text"], "今日未營運")

    def test_guides_and_timetables(self):
        guides = city_guides(CONFIG, THURSDAY, DATA)
        self.assertEqual(guides["往巨城"]["routes"][0]["alight"], "東門市場")
        self.assertEqual(guides["往巨城"]["transfer"]["to"], "巨城購物中心")
        self.assertIsNone(guides["往新竹火車站"]["transfer"])
        self.assertEqual(city_timetables(CONFIG, THURSDAY, DATA)["往巨城"][0]["times"], ["07:00", "15:00"])

    def test_bundled_snapshot_covers_every_configured_route(self):
        from services.commute.city_bus import load_config
        from services.commute.city_bus_schedule import load_schedule
        config, data = load_config(), load_schedule()
        for entries in config["destinations"].values():
            for entry in entries:
                self.assertTrue(any(item["route"] == entry["route"] and item["direction"] == entry["direction"]
                                    for item in data["routes"]), entry)


if __name__ == "__main__":
    unittest.main()
