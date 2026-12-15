from datetime import datetime, timedelta, timezone
from unittest import TestCase

from research.tools.commentary_opponent_rates import comparison, opponent_factor


class CommentaryOpponentRatesTests(TestCase):
    def test_opponent_adjustment_needs_distinct_earlier_fixtures(self):
        def row(pid, fixture, opponent, count):
            return {"player": pid, "fixture": fixture, "opponent": opponent,
                    "minutes": 90, "role": "Forward", "attempts": count}

        training = [row(1, 1, 7, 99), row(2, 1, 7, 3), row(3, 1, 7, 3), row(4, 3, 8, 0)]
        self.assertEqual(opponent_factor(training, 1, "Forward", 7, "attempts"), (1, 1))
        added = training + [row(2, 2, 7, 3)]
        factor, count = opponent_factor(added, 1, "Forward", 7, "attempts")
        self.assertEqual(count, 2)
        self.assertGreater(factor, 1)
        self.assertLess(factor, 4 / 3)

    def test_no_deadline_admission_of_late_training_rows(self):
        kickoff = datetime(2026, 12, 1, tzinfo=timezone.utc)
        common = {"role": "Forward", "minutes": 90, "opponent": 3, "attempts": 1, "on_target": 0}
        prior = [common | {"player": p, "week": 1, "fixture": 1, "kickoff": kickoff,
                          "available_at": kickoff + timedelta(days=10)} for p in (1, 2)]
        target = prior[0] | {"week": 2, "fixture": 2, "kickoff": kickoff + timedelta(days=5)}
        deadlines = {2: kickoff + timedelta(days=4)}
        self.assertEqual(comparison(prior + [target], deadlines, strict=True)["pooled"], {})
        scored = comparison(prior + [target], deadlines, strict=False)["pooled"]["attempts/all"]
        self.assertEqual(scored["opponent_neutral_rate"], scored["opponent_adjusted_rate"])
