from pathlib import Path
import unittest

import pandas as pd

from fpl_engine.position_research import top_tail
from fpl_engine.role_evidence import official_roles


class PositionResearchTests(unittest.TestCase):
    def test_top_tail_selected_by_prediction_not_realized_points(self):
        table = pd.DataFrame({"week": [1, 1], "id": [5, 9], "role": ["MID", "MID"],
                              "points": [2, 12], "recent5": [6, 4],
                              "direct_points": [6, 4], "conditional_points": [6, 4]})
        result = top_tail(table, "evaluation")
        self.assertEqual(len(result), 3)
        self.assertTrue(all(item["captain_candidate_points"] == 2 for item in result))
        self.assertTrue(all(item["top_overlap"] == 0 for item in result))

    def test_availability_is_bound_to_official_next_event(self):
        root = Path(__file__).resolve().parents[1] / "experiments/prospective"
        self.assertTrue(official_roles(root / "2026-27-gw13-matched-prior3")["availability_applies"])
        gw14 = official_roles(root / "2026-27-gw14")
        self.assertFalse(gw14["availability_applies"])
        self.assertEqual(gw14["coverage"]["next_availability"], 0)
        self.assertGreater(gw14["coverage"]["penalties_order"], 0)
