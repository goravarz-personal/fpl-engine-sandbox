import unittest

import pandas as pd

from fpl_engine.recency_research import adjust


class RecencyTests(unittest.TestCase):
    def test_role_window_uses_only_the_supplied_history(self):
        past = pd.DataFrame({"id": [1] * 5, "points": [0, 0, 3, 6, 9], "minutes": [90] * 5})
        target = pd.DataFrame({"id": [1, 2], "role": ["FWD", "GK"],
                               "recent5": [3.6, 2], "points": [100, 100]})
        result = adjust(target, past)
        self.assertEqual(result.role_window.tolist(), [6, 2])
        self.assertEqual(result.regime_blend.tolist(), [3.6, 2])
