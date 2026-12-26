import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import refresh_city_bus_schedule as refresh


def schedule(route, stops):
    return {
        "RouteName": {"Zh_tw": route},
        "SubRouteName": {"Zh_tw": route},
        "Direction": 0,
        "Timetables": [{
            "ServiceDay": {day: True for day in refresh.DAYS},
            "StopTimes": [
                {"StopName": {"Zh_tw": name}, "DepartureTime": time, "StopSequence": index}
                for index, (name, time) in enumerate(stops, start=1)
            ],
        }],
    }


class RefreshScheduleTests(unittest.TestCase):
    def test_main_fetches_all_routes_once_and_builds_route_and_transfer_data(self):
        schedules = [
            schedule(route, [(refresh.STOP, "08:00"), (refresh.KEY_STOPS[0], "08:10")])
            for route in refresh.ROUTES
        ]
        schedules.append(schedule(refresh.TRANSFER["route"], [
            (refresh.TRANSFER["from"], "09:00"),
            (refresh.TRANSFER["to"], "09:05"),
        ]))

        class Response:
            status_code = 200

            def raise_for_status(self):
                pass

            def json(self):
                return schedules

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "schedule.json"
            with patch.object(refresh, "get_token", return_value="token"), \
                 patch.object(refresh, "OUT", output), \
                 patch.object(refresh.requests, "get", return_value=Response()) as get, \
                 patch.object(refresh.time, "sleep") as sleep, \
                 contextlib.redirect_stdout(io.StringIO()):
                refresh.main()

            self.assertEqual(get.call_count, 1)
            request_filter = get.call_args.kwargs["params"]["$filter"]
            for route in refresh.ROUTES + [refresh.TRANSFER["route"]]:
                self.assertIn(f"RouteName/Zh_tw eq '{route}'", request_filter)
            sleep.assert_not_called()

            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([item["route"] for item in payload["routes"]], refresh.ROUTES)
            self.assertEqual(len(payload["transfer"]["schedules"]), 1)


if __name__ == "__main__":
    unittest.main()
