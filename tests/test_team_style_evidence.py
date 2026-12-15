import unittest

from research.tools.team_style_evidence import chronological_stability, proxy_values, run


class TeamStyleEvidenceTests(unittest.TestCase):
    def test_explicit_zero_and_missing_metrics_stay_distinct(self):
        self.assertEqual(proxy_values({"possessionPercentage": 51.5, "attFastbreak": 0}),
                         {"possession_percent": 51.5, "fast_break_shots": 0})
        with self.assertRaisesRegex(ValueError, "possessionPercentage"):
            proxy_values({"possessionPercentage": 101})

    def test_full_receipt_coverage_does_not_imply_coverage_for_a_sparse_metric(self):
        report = run()
        self.assertEqual(report["verified_fixtures"], 120)
        self.assertEqual(report["coverage"]["opponent_box_touches"], 240)
        self.assertEqual(report["missing"]["penalties_faced"], 136)

    def test_target_results_do_not_enter_fit(self):
        rows = [(1, 1, "home", "shots", 4), (2, 1, "home", "shots", 4),
                (1, 2, "home", "shots", 10), (2, 2, "home", "shots", 10)]
        result = chronological_stability(rows + [(7, 1, "home", "shots", 6)])
        self.assertEqual(result["metrics"]["shots"],
                         {"n": 1, "league_venue_mae": 1, "club_venue_mae": 0})
