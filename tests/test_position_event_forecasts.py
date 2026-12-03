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
