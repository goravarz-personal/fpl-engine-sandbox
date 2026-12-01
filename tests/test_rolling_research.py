import unittest

from fpl_engine.rolling_research import estimates, match_segment


class RollingForecastTests(unittest.TestCase):
    def test_preserves_blank_and_double_gameweek_counts(self):
        calendar = ((10, None, "a"), (10, None, "b"), (12, None, "c"),
                    (12, None, "d"), (13, None, "e"))
        self.assertEqual(len(match_segment(calendar, 10, None)), 2)
        self.assertEqual(match_segment(calendar, 11, None), ())
        self.assertIsNone(match_segment(calendar, 10, 3))
        self.assertEqual(len(match_segment(calendar, 10, 5)), 5)
        flat, shrunk = estimates(5, 2, match_segment(calendar, 10, 5), 10)
        self.assertEqual(flat, 25)
        self.assertLess(shrunk, flat)
        self.assertEqual(estimates(5, 2, match_segment(calendar, 10, None), 10), (10, 10))

    def test_weighted_decision_calendar_does_not_turn_blank_into_a_game(self):
        from fpl_engine.rolling_research import rolling_weekly_points

        calendar = ((10, None, "a"), (10, None, "b"), (12, None, "c"), (13, None, "d"))
        points = rolling_weekly_points(5, 2, calendar, 10, 4, 3)
        self.assertEqual(points[0], 10)
        self.assertEqual(points[1], 0)
        self.assertGreater(points[2], 2)
        self.assertLess(points[2], 5)
        self.assertEqual(points[3], 0)
