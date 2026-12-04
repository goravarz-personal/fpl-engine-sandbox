import unittest

from fpl_engine.minutes import counts
from research.tools.minutes_decision_replay import ORIGINS, estimate


class MinutesReplayTests(unittest.TestCase):
    def test_long_usage_preserves_probabilities_and_uses_old_roles(self):
        prior = counts([(0, 0), (0, 15), (1, 90)])
        short, long = estimate([(1, 90)] * 3, [(1, 90)] * 4, prior)
        self.assertGreater(long.expected_minutes, short.expected_minutes)
        self.assertLessEqual(long.expected_minutes, 90)
        self.assertLessEqual(long.probability_sixty, 1-long.probability_zero)
        self.assertEqual(max(ORIGINS), 12)
