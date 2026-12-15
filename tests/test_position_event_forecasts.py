from math import exp
import unittest

from research.tools.position_event_forecasts import expected_floor, goalkeeper_components


class GoalkeeperComponentTests(unittest.TestCase):
    def test_save_and_concession_thresholds(self):
        self.assertEqual(expected_floor(0, 3), 0)
        self.assertLess(expected_floor(2, 3), 2 / 3)
        self.assertGreater(expected_floor(3, 3), expected_floor(2, 3))

    def test_clean_sheet_requires_qualifying_minutes_probability(self):
        absent, clean = goalkeeper_components(0, 0, 2, 4)
        self.assertEqual((absent, clean), (0, 0))
        _, clean = goalkeeper_components(60, 0.7, 2, 4)
        self.assertAlmostEqual(clean, 0.7 * exp(-2))

    def test_future_fixture_projection_responds_to_opponent_and_venue(self):
        from datetime import datetime, timedelta, timezone
        from types import SimpleNamespace

        from fpl_engine.forecast import Fixture
        from research.tools.position_event_forecasts import scheduled_keeper_components

        deadline = datetime(2026, 12, 5, tzinfo=timezone.utc)
        snapshot = SimpleNamespace(
            week=14, deadline=deadline, fixtures=(
                Fixture(1, 14, 1, 2, deadline + timedelta(hours=8)),
                Fixture(2, 14, 3, 1, deadline + timedelta(days=3)),
                Fixture(3, 16, 1, 2, None),
            )
        )
        rows = scheduled_keeper_components(
            snapshot, 1, 90, 1, 3, {(1, "H"): [0], (1, "A"): [3]},
            {(2, "A"): [0], (3, "H"): [3]}, {"H": [2], "A": [1]},
        )
        self.assertGreater(rows[0]["clean_sheet_points"], rows[1]["clean_sheet_points"])
        self.assertEqual(rows[0]["save_points"], rows[1]["save_points"])
        self.assertEqual([row["week"] for row in rows], [14, 14, 16])
        self.assertNotIn("component_points", rows[2])
