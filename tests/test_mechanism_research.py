from pathlib import Path
import unittest

import pandas as pd


class MechanismAttributionTests(unittest.TestCase):
    def test_retained_attribution_reconciles_each_week(self):
        path = Path(__file__).resolve().parents[1] / "experiments/research/mechanism-v1/decisions.csv"
        for _, data in pd.read_csv(path).groupby(["season", "week"]):
            self.assertEqual(len(data), 5)
            self.assertEqual(data.incremental.sum(), data.net.iloc[-1] - data.net.iloc[0])
            self.assertTrue((data.net == data.starters + data.captain_bonus + data.autosub_points).all())
