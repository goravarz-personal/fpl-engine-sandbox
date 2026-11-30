from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.forecast import Fixture, Observation, Player, forecast


class ForecastTests(unittest.TestCase):
    def setUp(self):
        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        self.inputs = {
            "start_week": 12,
            "deadline": deadline,
            "players_captured_at": early,
            "fixtures_captured_at": early,
            "players": (Player(1, 1, "MID", 80), Player(2, 1, "MID", 45)),
            "fixtures": (Fixture(1, 12, 1, 2), Fixture(2, 12, 3, 1), Fixture(3, 15, 1, 2)),
            "covered_weeks": frozenset(range(12, 20)),
            "history": (
                Observation(1, "MID", 4, 11, 4, early),
                Observation(1, "MID", 5, 10, 0, early),
                Observation(1, "MID", 6, 11, 99, deadline),
                Observation(1, "MID", 7, 12, 99, early),
            ),
        }

    def test_horizons_count_fixtures_and_exclude_future_outcomes(self):
        known, new = forecast(**self.inputs)
        self.assertEqual(known.weekly_points, (4, 0, 0, 2, 0, 0, 0, 0))
        self.assertEqual(known.horizon_points, {3: 4, 5: 6, 6: 6, 8: 6})
        self.assertEqual(new.weekly_points, known.weekly_points)

    def test_missing_history_is_unknown_in_nonblank_weeks(self):
        self.inputs["history"] = ()
        result = forecast(**self.inputs)[0]
        self.assertEqual(result.weekly_points[:3], (None, 0, 0))
        self.assertIsNone(result.horizon_points[3])

    def test_rejects_late_capture_and_incomplete_schedule(self):
        with self.assertRaisesRegex(ValueError, "strictly precede"):
            forecast(**(self.inputs | {"fixtures_captured_at": self.inputs["deadline"]}))
        with self.assertRaisesRegex(ValueError, "complete forecast horizon"):
            forecast(**(self.inputs | {"covered_weeks": frozenset({12})}))
