import unittest

import numpy as np
import pandas as pd

from fpl_engine.challengers import add_rates, paired_interval


class ChallengerTests(unittest.TestCase):
    def test_recent_window_and_shrinkage_use_prior_rows(self):
        history = pd.DataFrame([
            {"id": 1, "role": "MID", "points": p, "minutes": 90} for p in (1, 2, 3, 4, 5, 12)
        ] + [{"id": 2, "role": "MID", "points": 0, "minutes": 0}])
        candidates = pd.DataFrame([{"id": 1, "role": "MID"}, {"id": 3, "role": "MID"}])
        result = add_rates(candidates, history)
        self.assertEqual(result.loc[0, "recent1"], 12)
        self.assertEqual(result.loc[0, "recent5"], 5.2)
        self.assertLess(result.loc[0, "shrink3"], 5.2)
        self.assertEqual(result.loc[1, "recent5"], history.points.mean())

    def test_paired_uncertainty_preserves_common_zero_deltas(self):
        self.assertEqual(paired_interval(np.zeros(4)), (0, 0))
