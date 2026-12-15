from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Player
from research.tools.packet_preflight import qualify_decision


class PacketPreflightTests(unittest.TestCase):
    def test_accepts_legal_hold_and_rejects_fabricated_resources(self):
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        market = {i: Player(i, i // 3, role, 50) for i, role in enumerate(roles)}
        prices = dict.fromkeys(market, 50)
        state = SimpleNamespace(bank_tenths=2, free_transfers=1)
        rules = SimpleNamespace(free_transfer_cap=5, hit_cost=4)
        xi = [0, 2, 3, 4, 5, 7, 8, 9, 10, 12, 13]
        plan = {"in": [], "out": [], "bank_tenths": 2, "free_transfers": 2, "hits": 0,
                "xi": xi, "weekly_xi": [xi], "bench": [1, 6, 11, 14], "captain": 0, "vice": 2}
        vector = {str(i): [2] for i in market}
        qualify_decision(plan, "hold", 1, prices, state, rules, market, vector)
        with self.assertRaisesRegex(ValueError, "rollover"):
            qualify_decision(plan | {"free_transfers": 3}, "hold", 1, prices, state, rules, market, vector)
        with self.assertRaisesRegex(ValueError, "armbands"):
            qualify_decision(plan | {"vice": 14}, "hold", 1, prices, state, rules, market, vector)
