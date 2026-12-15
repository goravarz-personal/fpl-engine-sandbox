import unittest

from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState, SeasonRules
from fpl_engine.forecast import Forecast, Player
from fpl_engine.transfers import SquadState
from research.tools.wildcard_continuation import wildcard_paths


class WildcardContinuationTests(unittest.TestCase):
    def test_distinct_paths_keep_their_own_ownership_and_allowance(self):
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        vectors = tuple(Forecast(Player(i, i // 3, role, 50), (2, 2))
                        for i, role in enumerate(roles))
        vectors += (Forecast(Player(15, 6, "FWD", 50), (10, 10)),)
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 0)
        rules = SeasonRules("test", "synthetic", 13, 5, 4,
                            ChipRules((Allowance(Chip.WILDCARD, 12, 13),), True))
        comparison = wildcard_paths(vectors, state, ChipState(), rules, 12)
        self.assertEqual(set(comparison), {"12", "13", "preserve"})
        self.assertEqual(comparison["12"]["played_chips"], ((12, Chip.WILDCARD),))
        self.assertEqual(comparison["12"]["weeks"][0]["incoming"], (15,))
        self.assertEqual(comparison["12"]["weeks"][1]["incoming"], ())
        self.assertEqual(comparison["12"]["weeks"][0]["free_transfers"], 0)
        self.assertEqual(comparison["preserve"]["weeks"][0]["incoming"], ())
        self.assertEqual(comparison["preserve"]["weeks"][1]["incoming"], (15,))
        self.assertEqual(comparison["12"]["net"] - comparison["preserve"]["net"], 16)
