import unittest

from fpl_engine.scoring import Outcome
from research.tools.same_xi_captaincy import add_context, choose_weight, summarize


class SameXICaptaincyTests(unittest.TestCase):
    def test_vice_and_oracle_regret_follow_legal_fixed_xi(self):
        actual = {1: Outcome("MID", 0, False), 2: Outcome("MID", 5, True),
                  3: Outcome("FWD", 10, True), 4: Outcome("FWD", 20, True)}
        row = add_context({"policy": (1, 2)}, actual, (1, 2, 3))["policy"]
        self.assertEqual((row["credited"], row["bonus"], row["regret"]), (2, 5, 5))
        actual[2] = Outcome("MID", -1, True)
        actual[3] = Outcome("FWD", 0, False)
        self.assertEqual(add_context({"policy": (1, 3)}, actual, (1, 2, 3))["policy"]["regret"], 0)

    def test_weight_selection_ties_favor_less_shrinkage(self):
        from collections import Counter

        self.assertEqual(choose_weight(Counter({.2: 10, .375: 10})), .2)
        self.assertEqual(choose_weight(Counter()), 0)

    def test_official_two_origins_do_not_report_a_block_interval(self):
        weeks = [{"policies": {"recent_five": {"captain": 1, "vice": 2, "bonus": 6,
                                               "regret": 0, "role": "MID"}}}]
        self.assertIsNone(summarize(weeks, uncertainty=False)["recent_five"]["same_xi_paired_delta_interval"])
