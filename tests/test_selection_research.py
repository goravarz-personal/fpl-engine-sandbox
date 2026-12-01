import unittest

import pandas as pd

from fpl_engine.selection_research import calibrate


class SelectionResearchTests(unittest.TestCase):
    def test_heldout_labels_cannot_change_weighted_calibration(self):
        data = pd.DataFrame({"week": [1, 1, 1, 2], "role": ["MID"] * 4,
                             "direct_points": [1, 4, 8, 5], "points": [0, 3, 6, 99]})
        before = calibrate(data, [1])
        data.loc[data.week == 2, "points"] = -50
        after = calibrate(data, [1])
        pd.testing.assert_series_equal(before.selection_weighted, after.selection_weighted)
        pd.testing.assert_series_equal(before.uniform, after.uniform)
