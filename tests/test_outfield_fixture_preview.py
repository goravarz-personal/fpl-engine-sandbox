import unittest

from research.tools.outfield_fixture_preview import FIELDS, capped_weekly


class FixtureAggregationTests(unittest.TestCase):
    def test_double_sum_blank_zero_and_unknown_stays_unknown(self):
        values = dict.fromkeys(FIELDS, 1.25)
        fixtures = [{"week": 14, **values}, {"week": 14, **values}, {"week": 16}]
        out = capped_weekly(fixtures, 14)
        self.assertEqual(out[14]["included_fixtures"], 2)
        self.assertEqual(out[14]["goal_points"], 2.5)
        self.assertEqual(out[15]["goal_points"], 0)
        self.assertIsNone(out[16]["goal_points"])
        self.assertNotIn(17, out)
