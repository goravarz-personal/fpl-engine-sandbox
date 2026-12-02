import unittest
from research.tools.starting_minutes import origin_features


class StartingMinutesTests(unittest.TestCase):
    def test_target_and_future_rows_cannot_change_predictors(self):
        prior = [(9, 7, 0, 15, 1), (10, 7, 1, 90, 6)]
        before = origin_features(prior + [(11, 7, 1, 90, 12)], 11)[0]
        after = origin_features(prior + [(11, 7, 0, 20, 1), (12, 7, 0, 0, 0)], 11)[0]
        self.assertEqual(before[4:], after[4:])
