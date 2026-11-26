from datetime import datetime, timedelta
import unittest

from services.commute.campus_bus import (
    TAIPEI, _position_along_leg, campus_bus_paths, campus_bus_stop_markers, estimate_campus_buses, load_campus_bus,
    scheduled_campus_trips,
)


class CampusBusMapTests(unittest.TestCase):
    def test_upcoming_trip_can_be_buffered_without_showing_it_early(self):
        data, paths = load_campus_bus(), campus_bus_paths()
        departure = datetime(2026, 11, 20, 7, 20, tzinfo=TAIPEI)
        before = departure - timedelta(seconds=70)
        self.assertEqual(estimate_campus_buses(before, data, paths), [])
        self.assertEqual(scheduled_campus_trips(before, data, paths, horizon_seconds=60), [])
        [trip] = scheduled_campus_trips(before, data, paths, horizon_seconds=120)
        self.assertEqual(trip["departure_ms"], int(departure.timestamp() * 1000))
        self.assertEqual(trip["id"], estimate_campus_buses(departure, data, paths)[0]["id"])

    def test_every_named_stop_has_a_marker_and_south_platforms_are_distinct(self):
        data = load_campus_bus()
        stops = campus_bus_stop_markers(data)
        self.assertEqual({stop["name"] for stop in stops}, set(data["stops"]))
        south = [stop for stop in stops if stop["name"] == "南門停車場"]
        self.assertEqual({stop["line"] for stop in south}, {"紅線", "綠線"})
        self.assertEqual(len({(stop["lat"], stop["lng"]) for stop in south}), 2)

    def test_distance_interpolation_handles_unequal_road_segments(self):
        points = [[120.99, 24.79], [120.9902, 24.79], [120.991, 24.79]]
        lng, lat, bearing = _position_along_leg(points, 0.5)
        self.assertAlmostEqual(lng, 120.9905)
        self.assertAlmostEqual(lat, 24.79)
        self.assertAlmostEqual(bearing, 90)

    def test_active_bus_uses_its_first_road_leg_and_does_not_duplicate_return_times(self):
        data, paths = load_campus_bus(), campus_bus_paths()
        when = datetime(2026, 11, 20, 7, 21, tzinfo=TAIPEI)
        buses = estimate_campus_buses(when, data, paths)
        self.assertEqual(len(buses), 1)
        bus = buses[0]
        expected = _position_along_leg(paths["紅線"][0], 0.5)
        self.assertEqual(bus["origin"], "北校門口")
        self.assertEqual(bus["next_stop"], "綜二館")
        self.assertEqual((bus["lng"], bus["lat"], bus["heading"]), expected)
        later = estimate_campus_buses(when.replace(minute=28), data, paths)
        self.assertEqual([bus["departure"] for bus in later], ["07:20"])

    def test_saturday_without_routes_and_closed_or_expired_dates_show_no_bus(self):
        data, paths = load_campus_bus(), campus_bus_paths()
        for when in [(2026, 11, 21, 8, 45), (2026, 12, 25, 8, 15), (2027, 1, 4, 8, 15)]:
            self.assertEqual(estimate_campus_buses(datetime(*when, tzinfo=TAIPEI), data, paths), [])

    def test_special_timetable_overrides_regular_service(self):
        data, paths = load_campus_bus(), campus_bus_paths()
        when = datetime(2026, 11, 11, 8, 1, tzinfo=TAIPEI)
        self.assertEqual([bus["departure"] for bus in estimate_campus_buses(when, data, paths)], ["08:00"])


if __name__ == "__main__":
    unittest.main()
