import unittest

from research.tools.usage_prior_coverage import empirical_support


class UsagePriorCoverageTest(unittest.TestCase):
    def test_empirical_range_uses_observed_minutes_and_preserves_zeroes(self):
        self.assertIsNone(empirical_support([]))
        result = empirical_support([(0, 0), (0, 15), (1, 90), (1, 60)])
        self.assertEqual(result["n"], 4)
        self.assertEqual(result["empirical_minutes_p10_p90"], [0, 90])
        self.assertEqual(result["estimate"]["probability_zero"], .25)
        self.assertEqual(result["estimate"]["probability_start"], .5)
