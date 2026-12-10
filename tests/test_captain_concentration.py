import unittest

from fpl_engine.scoring import Outcome
from research.tools.captain_concentration import armbands, dominant, impact


class CaptainConcentrationTests(unittest.TestCase):
    def test_dominance_ties_are_reproducible_and_no_history_leaves_unrestricted(self):
        self.assertIsNone(dominant({}))
        self.assertEqual(dominant({4: 3, 2: 3, 1: 1}), 2)

    def test_omitted_player_keeps_xi_slot_but_cannot_captain_or_be_vice(self):
        xi = (1, 2, 3, 4)
        self.assertEqual(armbands(xi, {1: 4, 2: 3, 3: 2, 4: 1}, omit=2), (1, 3))
        row = {"week": 14, "xi": xi, "estimates": {
            "recent_five": {1: 4, 2: 3, 3: 2, 4: 1},
            "own_older_fixed": {1: 4, 2: 1, 3: 3, 4: 2}},
            "actual": {1: Outcome("MID", 0, False), 2: Outcome("MID", 8, True),
                       3: Outcome("MID", 5, True), 4: Outcome("FWD", 1, True)}}
        self.assertEqual(impact([row], [None])["net_delta"], -3)
        stressed = impact([row], [2])
        self.assertEqual(stressed["net_delta"], 0)
        self.assertEqual(stressed["weeks"][0]["policies"]["recent_five"]["credited"], 3)
        self.assertEqual(row["xi"], xi)
