from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Forecast, Player
from fpl_engine.transfers import SquadState
from research.tools.premium_wildcard import compare


class PremiumWildcardTests(unittest.TestCase):
    def test_preowned_premium_path_values_sale_and_later_captain(self):
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        vectors = tuple(Forecast(Player(i, i // 3, role, 50), (2, 2))
                        for i, role in enumerate(roles))
        vectors += (Forecast(Player(15, 8, "FWD", 50), (4, 6)),)
        ownership = tuple((i, 48 if i == 12 else 50) for i in range(15))
        state = SquadState(ownership, 1, 1)
        snapshot = SimpleNamespace(history=(), fixtures=(), week=14)
        rules = SimpleNamespace(free_transfer_cap=5, hit_cost=4)
        report = compare(snapshot, vectors, state, 12, 2, rules)
        self.assertEqual(report["sale_tenths"], 49)
        self.assertIn(12, dict(report["options"]["included"]["roster"]))
        excluded = report["options"]["excluded"]
        self.assertNotIn(12, dict(excluded["roster"]))
        self.assertEqual(excluded["weekly"][1]["captain_points"], 6)
        self.assertEqual(excluded["next_free_transfers"], 1)
        self.assertEqual(excluded["hits"], 0)
        repurchase = excluded["frozen_price_buyback"]
        self.assertEqual(repurchase["replacement_sale_tenths"], 50)
        self.assertEqual(repurchase["maximum_affordable_price_tenths_with_same_sale"], 50)
        self.assertEqual(repurchase["hit_points"], 0)

    def test_joint_captains_include_later_bonus_in_the_solver(self):
        from fpl_engine.transfers import optimize

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        vectors = tuple(Forecast(Player(i, i // 3, role, 50), (2, 6 if i == 12 else 2))
                        for i, role in enumerate(roles))
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        ordinary = optimize(vectors, state, 2, include_captain=True)
        shared = optimize(vectors, state, 2, include_captain=True, include_future_captains=True)
        self.assertEqual(shared.net_expected_points - ordinary.net_expected_points, 6)
