import unittest

from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.player_fixture_forecasts import points_profile, run_origin


class PlayerFixtureForecastTests(unittest.TestCase):
    def test_tail_and_form_coverage_preserve_missing_history(self):
        pmf = points_profile({-1: .2, 0: .1, 2: .2, 7: .5})
        self.assertAlmostEqual(pmf["probability_0_to_2_points"], .3)
        self.assertEqual(pmf["probability_7_plus"], .5)
        self.assertEqual(pmf["probability_10_plus"], 0)
        rows = run_origin(GW14, SHA14)["players"]
        self.assertEqual(len(rows), 675)
        for row in rows:
            slots = row["fixture_slots"]
            if len(slots) == 1 and slots[0]["prediction"] is not None:
                self.assertEqual(row["round_expected_points"], slots[0]["prediction"]["expected_points"])
        self.assertFalse(any(row["form"].get(12, {}).get("complete") for row in rows))
