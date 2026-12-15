from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from research.tools.opponent_formation_readiness import compare


class OpponentFormationReadinessTests(TestCase):
    def test_completed_but_late_sheets_are_not_strict_predictors(self):
        start = datetime(2026, 8, 1, tzinfo=timezone.utc)
        fixtures = [SimpleNamespace(fixture_id=i, week=i, home=1, away=2, finished=True,
                                    kickoff_at=start + timedelta(days=i)) for i in range(1, 5)]
        deadlines = {f.week: f.kickoff_at - timedelta(hours=1) for f in fixtures}
        reports = [SimpleNamespace(fixture_id=f.fixture_id, club=club, formation="433",
                                   manager=club, starters=tuple(range(11)),
                                   published_at=start + timedelta(days=10))
                   for f in fixtures for club in (1, 2)]
        self.assertEqual(compare(fixtures, reports, deadlines, strict=False)["eligible_target_sides"], 2)
        strict = compare(fixtures, reports, deadlines, strict=True)
        self.assertEqual(strict["eligible_target_sides"], 0)
        self.assertIsNone(strict["supported_paired_accuracy_delta"])
