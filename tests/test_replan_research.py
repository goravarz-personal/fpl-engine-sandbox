import unittest

from fpl_engine.replan_research import matched_totals


class ReplanResearchTests(unittest.TestCase):
    def test_counterfactual_excludes_unmatched_windows_and_keeps_hit_cost(self):
        paths = {"paid": [4, 15, 7, 9, 6], "free": [8, 12, 7], "hold": [7, 11, 5, 3, 8]}
        self.assertEqual(list(matched_totals(paths)), [
            {"scored_calendar_weeks": 1, "paid": 4, "free": 8, "hold": 7},
            {"scored_calendar_weeks": 3, "paid": 26, "free": 27, "hold": 23},
        ])

    def test_paid_and_free_paths_replan_after_the_same_changed_forecast(self):
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.transfers import SquadState, optimize

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        base = tuple(Forecast(Player(i, i // 3, role, 50), (2,)) for i, role in enumerate(roles))
        origin = SquadState(tuple((i, 50) for i in range(15)), 0, 0)
        early = base + (Forecast(Player(15, 5, "MID", 50), (12,)),)
        paid = optimize(early, origin, 1)
        free = optimize(early, origin, 1, max_transfers=origin.free_transfers)
        self.assertEqual((paid.incoming, paid.hit_points), ((15,), 4))
        self.assertEqual((free.incoming, free.hit_points), ((), 0))

        changed = base + (
            Forecast(Player(15, 5, "MID", 50), (10,)),
            Forecast(Player(16, 6, "MID", 50), (14,)),
        )
        paid_replan = optimize(changed, paid.state, 1, max_transfers=paid.state.free_transfers)
        free_replan = optimize(changed, free.state, 1, max_transfers=free.state.free_transfers)
        self.assertEqual(paid_replan.incoming, free_replan.incoming)
        self.assertEqual(paid_replan.incoming, (16,))
        self.assertIn(15, dict(paid_replan.state.purchase_prices))
        self.assertNotIn(15, dict(free_replan.state.purchase_prices))
