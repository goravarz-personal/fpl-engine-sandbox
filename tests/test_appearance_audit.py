from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from fpl_engine.appearance_audit import forecast_usage, score_usage
from fpl_engine.forecast import Fixture, Player
from fpl_engine.usage_inputs import UsageLabel


class AppearanceAuditTests(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime(2026, 12, 5, 11, tzinfo=timezone.utc)
        self.snapshot = SimpleNamespace(week=14, deadline=self.deadline,
                                       players=(Player(1, 1, "MID", 51), Player(2, 2, "MID", 50)),
                                       fixtures=(Fixture(50, 14, 1, 2),))
        t = self.deadline - timedelta(days=1)
        self.history = (UsageLabel(1, 48, 12, 1, 90, 8, t),
                        UsageLabel(1, 49, 13, 0, 15, 1, t),
                        UsageLabel(2, 49, 13, 0, 0, 0, t))

    def test_actual_targets_score_on_identical_observations(self):
        forecasts = forecast_usage(self.snapshot, self.history)
        actual = UsageLabel(1, 50, 14, 1, 90, 6, self.deadline + timedelta(days=1))
        report = score_usage([(forecasts[(1, 50)], actual)])
        self.assertEqual(report["observations"], 1)
        for policy in report["metrics"].values():
            self.assertGreater(policy["minutes_mae"], 0)
            self.assertGreater(policy["start"]["brier"], 0)
            self.assertEqual(policy["start"]["calibration"][0]["n"], 1)
            self.assertEqual(policy["substitute"]["n"], 0)

    def test_late_label_rejected_and_missing_targets_unscored(self):
        late = UsageLabel(1, 49, 13, 0, 0, 0, self.deadline)
        with self.assertRaisesRegex(ValueError, "prior labels"):
            forecast_usage(self.snapshot, [late])
        self.assertEqual(score_usage([])["status"], "no_eligible_outcomes")

    def test_fixture_probabilities_and_role_fallback(self):
        forecasts = forecast_usage(self.snapshot, self.history)
        a = forecasts[(1, 50)]["last_five_shrunk"]
        self.assertGreater(a["probability_start"], forecasts[(2, 50)]["last_five_shrunk"]["probability_start"])
        self.assertAlmostEqual(a["start_minutes"], 90)
        self.assertAlmostEqual(a["substitute_minutes"], 15)
        self.assertLess(a["probability_zero"], 1)
