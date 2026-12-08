import unittest

from research.tools.joint_score_distribution import minute_band, pmfs, summary


class JointScoreDistributionTests(unittest.TestCase):
    def test_minutes_hurdle_is_normalized_and_preserves_negative_points(self):
        role = [(0, 0), (0, -1), (1, 1), (2, 8), (2, 3)]
        recent = [(0, 0), (0, 0), (2, 8)]
        forecasts = pmfs(role, recent)
        for forecast in forecasts.values():
            self.assertAlmostEqual(sum(forecast.values()), 1)
            self.assertGreater(forecast[-1], 0)
        self.assertAlmostEqual(forecasts["minutes_hurdle"][8], (1 + 3 * .4) / 6 * (1 + 3 * .5) / 4)
        unobserved = pmfs(role, [])
        for score, rate in unobserved["position"].items():
            self.assertAlmostEqual(rate, unobserved["minutes_hurdle"][score])
        self.assertEqual([minute_band(n) for n in (0, 1, 59, 60, 90)], [0, 1, 1, 2, 2])

    def test_integer_crps_and_thresholds(self):
        perfect = summary([(5, {8: 1.0}, 8)])
        self.assertEqual(perfect["crps"], 0)
        self.assertEqual(perfect["tails"][7]["top_20_hits"], 1)
        self.assertEqual(perfect["tails"][10]["brier"], 0)

        uncertain = summary([(5, {-1: .5, 1: .5}, 1)])
        self.assertEqual(uncertain["crps"], .5)
        self.assertEqual(uncertain["mae"], 1)
        self.assertEqual(uncertain["rmse"], 1)
        self.assertEqual(uncertain["central_80_interval"], {"observed_coverage": 1, "mean_width": 2})
        self.assertEqual(summary([(5, {0: 1}, 2)])["outside_empirical_support"], {"below": 0, "above": 1})

    def test_research_ownership_falls_back_on_unavailable_blank_or_double(self):
        from collections import Counter
        from fpl_engine.forecast import Forecast, Player
        from research.tools.joint_score_ownership import challenger_vectors

        found = tuple(Forecast(Player(pid, pid, "MID", 50), (point, 8))
                      for pid, point in enumerate((2, None, 2, 2, 3), 1))
        predictions = {pid: {"minutes_hurdle": {0: .5, 10: .5}} for pid in (1, 2, 3, 4)}
        result = challenger_vectors(found, predictions, Counter({1: 1, 2: 1, 3: 0, 4: 2, 5: 1}))
        self.assertEqual([row.weekly_points for row in result], [(5, 8), (None, 8), (2, 8), (2, 8), (3, 8)])
