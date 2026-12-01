import unittest

import pandas as pd

from fpl_engine.decision_risk import paired_risk


class DecisionRiskTests(unittest.TestCase):
    def test_leave_one_out_and_contiguous_blocks(self):
        data = []
        for week, delta in zip((1, 2, 3, 8), (3, -2, 1, 10)):
            data += [dict(season="test", week=week, policy="base", net=50),
                     dict(season="test", week=week, policy="test", net=50 + delta)]
        result = paired_risk(pd.DataFrame(data), "base").set_index("policy").loc["test"]
        self.assertEqual(result.net_delta, 12)
        self.assertEqual(result.leave_one_out_low, 2)
        self.assertEqual(result.leave_one_out_high, 14)
        self.assertTrue(pd.isna(result.block_length))
