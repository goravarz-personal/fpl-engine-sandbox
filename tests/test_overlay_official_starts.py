import pandas as pd
import unittest

from research.tools.overlay_official_starts import overlay


class OfficialStartsOverlayTests(unittest.TestCase):
    def test_official_overlay_requires_positive_minutes_and_preserves_original_rows(self):
        raw = pd.DataFrame({"fixture": [8] * 23, "element": range(23), "GW": [2] * 23,
                            "starts": [0] * 23, "minutes": [75] * 22 + [15]})
        receipt = {"fixture": 8, "event": 2, "http": 200, "captured_at": "2026-12-02T12:00:00Z",
                   "sha256": "c" * 64, "teams": {"home_team": {"fpl_starters": list(range(11))},
                                                "away_team": {"fpl_starters": list(range(11, 22))}}}
        self.assertEqual(overlay(raw, {"records": [receipt]}, 2).starts.sum(), 22)
        self.assertEqual(raw.starts.sum(), 0)
        raw.loc[0, "minutes"] = 0
        with self.assertRaisesRegex(ValueError, "conflicts"):
            overlay(raw, {"records": [receipt]}, 2)
