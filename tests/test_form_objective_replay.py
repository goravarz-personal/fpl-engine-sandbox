from collections import Counter
import unittest
from unittest.mock import patch

from research.tools.form_objective_replay import choose, replay
from research.tools.same_xi_captaincy import WEIGHTS


class FormObjectiveReplayTests(unittest.TestCase):
    def test_tied_or_empty_training_preserves_recent_five(self):
        self.assertEqual(choose(Counter()), 0)
        self.assertEqual(choose(Counter(dict.fromkeys(WEIGHTS, 9))), 0)

    def test_season_uses_only_supplied_training_totals(self):
        past = {name: Counter(dict.fromkeys(WEIGHTS, 9)) for name in ("aggregate", "aggregate_mae", "selected")}
        past["selected"][.6] = 2
        with patch("research.tools.form_objective_replay.evaluate", return_value=None):
            result, new = replay([], past, {"FWD": Counter({0: 5, 1: 0, .2: 5, .375: 5, .6: 5})})
        self.assertEqual(result["weights"], {"aggregate": 0, "aggregate_mae": 0, "selected": .6})
        self.assertEqual(new["selected"], {})
        self.assertEqual(result["position_weights"], {"DEF": 0, "FWD": 1, "GK": 0, "MID": 0})
