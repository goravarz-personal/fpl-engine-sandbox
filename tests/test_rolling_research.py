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

    def test_free_only_planner_cannot_buy_on_zero_free_transfers(self):
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.planning import plan_sequence
        from fpl_engine.transfers import SquadState

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        players = tuple(Forecast(Player(i, i // 3, role, 50), (2, 2))
                        for i, role in enumerate(roles))
        target = Forecast(Player(15, 6, "MID", 50), (20, 20))
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 0)
        plan = plan_sequence(players + (target,), state, 2, free_only=True)
        self.assertEqual(plan.weeks[0].incoming, ())
        self.assertEqual(plan.weeks[1].incoming, (15,))
        self.assertEqual(sum(week.hit_points for week in plan.weeks), 0)
