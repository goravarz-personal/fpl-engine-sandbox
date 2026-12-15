import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from fpl_engine.forecast import Fixture
from research.tools.manager_lineup_persistence import predict, replay


class ManagerLineupPersistenceTests(unittest.TestCase):
    def setUp(self):
        start = datetime(2026, 9, 1, tzinfo=UTC)
        self.kickoffs = [start + timedelta(days=7 * i) for i in range(4)]
        self.deadlines = {i: kickoff - timedelta(hours=1)
                          for i, kickoff in enumerate(self.kickoffs, 1)}
        self.fixtures = [Fixture(i, i, home, away, kickoff, True)
                         for i, ((home, away), kickoff) in enumerate(
                             zip(((1, 2), (1, 3), (4, 1), (1, 5)), self.kickoffs), 1)]
        self.reports = [self.report(i, 20, "4231", "old") for i in (1, 2)] + [
            self.report(3, 10, "433", "old"), self.report(4, 20, "4231", "new"),
        ]

    def report(self, fixture, first, shape, manager, *, available_at=None):
        return SimpleNamespace(fixture_id=fixture, club=1, manager=manager,
                               formation=shape, starters=frozenset(range(first, first + 11)),
                               published_at=available_at or self.kickoffs[fixture - 1] + timedelta(hours=3))

    def test_same_venue_and_three_fixtures_versus_most_recent(self):
        forecasts = predict(list(zip(self.reports[:3], (True, True, False))), home=True)
        self.assertEqual(forecasts["last_xi"], (self.reports[2].starters, "433"))
        self.assertEqual(forecasts["last_same_venue"], (self.reports[1].starters, "4231"))
        self.assertEqual(forecasts["prior_three_frequency"], forecasts["last_same_venue"])
        output = replay(self.fixtures, self.reports, self.deadlines, strict=True)
        self.assertEqual(output["all"]["fixture_sides"], 1)
        self.assertEqual(output["all"]["arms"]["last_xi"]["mean_correct_starters"], 1)
        self.assertEqual(output["observed_manager_change"]["fixture_sides"], 1)

    def test_exact_deadline_receipt_and_calendar_gap_do_not_qualify(self):
        self.reports[0].published_at = self.deadlines[4]
        strict = replay(self.fixtures, self.reports, self.deadlines, strict=True)
        self.assertEqual(strict["excluded"]["prior_report_received_too_late"], 1)
        exploratory = replay(self.fixtures, self.reports, self.deadlines, strict=False)
        self.assertEqual(exploratory["all"]["fixture_sides"], 1)
        missing = replay(self.fixtures, self.reports[1:], self.deadlines, strict=False)
        self.assertEqual(missing["excluded"]["missing_prior_complete_match_sheet"], 1)
        unknown = self.fixtures + [Fixture(100, 3, 1, 6, None, True)]
        blocked = replay(unknown, self.reports, self.deadlines, strict=False)
        self.assertEqual(blocked["all"]["fixture_sides"], 0)
