from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.models import ValidationPrediction, walk_forward_calibration


class WalkForwardCalibrationTests(unittest.TestCase):
    def test_requires_distinct_prior_settled_origins_and_complete_targets(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        day = timedelta(days=1)
        rows = tuple(ValidationPrediction(start+i*day, start+i*day-day/2, start+i*day+day/2,
                                          {"accurate": 2, "biased": 4}, 2) for i in range(4))
        result = walk_forward_calibration(rows, audit_at=start+3*day+day/4)
        self.assertEqual([r["status"] for r in result],
                         ["insufficient_prior_origins", "insufficient_prior_origins", "scored",
                          "incomplete_outcomes"])
        self.assertAlmostEqual(result[2]["metrics"]["calibrated"]["rmse"], 0)
        self.assertEqual(result[2]["metrics"]["equal"]["rmse"], 1)
