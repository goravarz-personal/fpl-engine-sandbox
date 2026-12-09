from datetime import datetime, timedelta, timezone
from unittest import TestCase

from research.tools.player_commentary_readiness import coverage


class CommentaryReadinessTests(TestCase):
    def test_late_evidence_and_aggregate_mismatch_do_not_count_as_complete(self):
        received = datetime(2026, 12, 9, tzinfo=timezone.utc)
        good = {"attempts_reconciled": True, "on_target_reconciled": True}
        row = {"available_at": received.isoformat(), "teams": {"home": good, "away": good},
               "fpl_id_crosswalk": {"one": 1, "two": 2}, "provider_player_attempts": {"one": {}, "three": {}},
               "text_verified_shooter_keeper_pairs": [{"shooter": "one", "keeper": "two"},
                                                       {"shooter": "three", "keeper": "two"}]}
        report = {"fixtures": {"1": row, "2": row | {"teams": {"home": good, "away": good |
                                                              {"attempts_reconciled": False}}}}}
        self.assertEqual(coverage(report, received)["known_returned_fixtures"], 0)
        self.assertEqual(coverage(report, received + timedelta(seconds=1)), {
            "known_returned_fixtures": 2, "both_team_totals_reconciled_fixtures": 1,
            "unique_mapped_shooters_in_reconciled_fixtures": 1,
            "positive_mapped_shooter_keeper_links": 2,
        })

    def test_repeat_support_requires_two_distinct_complete_fixtures(self):
        from research.tools.player_commentary_readiness import repeated_coverage

        received = datetime(2026, 12, 9, tzinfo=timezone.utc)
        cutoff = received + timedelta(seconds=1)
        good = {"attempts_reconciled": True, "on_target_reconciled": True}
        row = {"available_at": received.isoformat(), "teams": {"home": good, "away": good},
               "fpl_id_crosswalk": {"one": 1}, "provider_player_attempts": {"one": {}},
               "text_verified_shooter_keeper_pairs": []}
        one, two = ({"fixtures": {str(i): row}} for i in (1, 2))
        key = "players_with_positive_shots_in_multiple_reconciled_fixtures"
        self.assertEqual(repeated_coverage((one,), cutoff)[key], 0)
        self.assertEqual(repeated_coverage((one, two), cutoff)[key], 1)
        with self.assertRaisesRegex(ValueError, "overlap"):
            repeated_coverage((one, one), cutoff)
