import unittest

from research.tools.keeper_opportunity_coverage import run


class KeeperOpportunityCoverageTests(unittest.TestCase):
    def test_verified_full_match_sample_and_shot_bounds(self):
        report = run()
        self.assertEqual(report["fixture_keepers"], 230)
        self.assertEqual(report["keepers"], 23)
        self.assertEqual(set(report["by_week"]), set(range(3, 15)))
        self.assertTrue(all(0 <= r["saves"] <= r["opposing_team_shots_on_target"]
                            for r in report["observations"]))
