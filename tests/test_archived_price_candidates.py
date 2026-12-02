import unittest

import pandas as pd

from research.tools.midfielder_verified_prices import registered_candidates


class ArchivedPriceCandidateTests(unittest.TestCase):
    def test_candidate_pool_uses_latest_history_and_archived_market(self):
        history = pd.DataFrame({"id": [3, 3, 9], "week": [1, 4, 4],
                                "price": [50, 51, 40], "role": ["DEF"] * 3})
        payload = {"elements": [{"id": 3, "team": 5, "element_type": 3},
                                {"id": 7, "team": 5, "element_type": 4}]}
        rows = registered_candidates(history, payload, {3: 58, 7: 50}, {5: "Club"})
        self.assertEqual(rows[["id", "week", "price", "role", "team_name"]].values.tolist(),
                         [[3, 4, 58, "MID", "Club"]])
