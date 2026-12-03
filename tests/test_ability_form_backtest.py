from datetime import datetime, timedelta, timezone
import unittest

from research.tools.ability_form_backtest import eligible_training, evaluate


class AbilityFormTest(unittest.TestCase):
    def test_prior_round_and_kickoff_cutoff_both_required(self):
        cutoff = datetime(2026, 4, 3, tzinfo=timezone.utc)
        self.assertTrue(eligible_training(12, 13, cutoff - timedelta(hours=5), cutoff))
        self.assertFalse(eligible_training(12, 13, cutoff - timedelta(hours=4), cutoff))
        self.assertFalse(eligible_training(13, 13, cutoff - timedelta(days=2), cutoff))

    def test_exact_duplicates_are_removed_and_conflicts_rejected(self):
        row = {"position": "FWD", "element": "1", "fixture": "1", "GW": "1",
               "kickoff_time": "2026-08-01T15:00:00Z", "expected_goals": "0.4",
               "goals_scored": "0", "minutes": "90", "total_points": "2"}
        self.assertEqual(evaluate([row, dict(row)])["coverage"]["exact_duplicate_rows_removed"], 1)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            evaluate([row, row | {"total_points": "3"}])
