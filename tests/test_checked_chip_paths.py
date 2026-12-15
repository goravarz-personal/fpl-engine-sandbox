import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fpl_engine.chips import Allowance, Chip, ChipRules
from fpl_engine.forecast import Forecast, Player
from fpl_engine.scoring import Outcome
from fpl_engine.transfers import SquadState
from research.tools.checked_chip_paths import plan, score


class CheckedChipPathsTests(unittest.TestCase):
    def test_planning_carries_wildcard_but_restores_free_hit_while_retaining_ledger(self):
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        vectors = tuple(Forecast(Player(i, i // 3, role, 50), (2,))
                        for i, role in enumerate(roles, start=1))
        vectors += (Forecast(Player(16, 8, "FWD", 40), (8,)),)
        state = SquadState(tuple((i, 50) for i in range(1, 16)), 0, 1)
        rules = SimpleNamespace(chips=ChipRules(tuple(Allowance(chip, 13, 14) for chip in Chip), True),
                                hit_cost=4, free_transfer_cap=5)
        markets = [(SimpleNamespace(week=w, history=(), fixtures=()), vectors, rules, None, None)
                   for w in (13, 14)]
        with patch("research.tools.checked_chip_paths.draft_squad", return_value=state):
            _, paths, excluded = plan(markets)
        self.assertFalse(excluded)
        fh_first, fh_next = paths["free_hit_13"]
        wc_first, wc_next = paths["wildcard_13"]
        self.assertIn(16, dict(fh_first["active"]["purchase_prices"]))
        self.assertNotIn(16, dict(fh_next["before"]["purchase_prices"]))
        self.assertEqual(fh_next["before"], fh_first["before"])
        self.assertEqual(fh_next["ledger"], ((13, Chip.FREE_HIT),))
        self.assertIn(16, dict(wc_next["before"]["purchase_prices"]))
        self.assertEqual(wc_next["before"], wc_first["carried"])
        self.assertEqual(wc_first["incoming_buy_tenths"], {16: 40})
        self.assertEqual(wc_first["carried"]["free_transfers"], 1)

    def test_scoring_never_fills_missing_labels_and_uses_vice_triple_bonus(self):
        roles = ["GK"] + ["DEF"] * 3 + ["MID"] * 4 + ["FWD"] * 3 + ["GK", "DEF", "DEF", "MID"]
        labels = {i: Outcome(role, 2, True) for i, role in enumerate(roles, start=1)}
        labels[5] = Outcome("MID", 0, False)
        row = {"xi": tuple(range(1, 12)), "bench": (12, 15, 13, 14), "chip": Chip.TRIPLE_CAPTAIN,
               "captain": 5, "vice": 6, "hits": 4}
        checked = SimpleNamespace(players=labels, excluded={})
        counted = score(row, checked)
        self.assertEqual(counted["bonus_player"], 6)
        self.assertEqual(counted["captain_bonus"], 4)
        self.assertEqual(counted["substitutions"], ((5, 15),))
        self.assertEqual(counted["points"], 22)
        labels.pop(13)
        self.assertEqual(score(row, checked), {"missing": {13: "missing"}})
