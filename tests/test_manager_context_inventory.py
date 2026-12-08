from datetime import datetime, timedelta, timezone
from dataclasses import replace
import unittest

from fpl_engine.football import TeamReport
from fpl_engine.forecast import Fixture
from research.tools.manager_context_inventory import league_turnarounds, manager_spells


class ManagerContextInventoryTests(unittest.TestCase):
    def setUp(self):
        self.cutoff = datetime(2026, 12, 8, tzinfo=timezone.utc)
        kickoff = self.cutoff - timedelta(days=2)
        self.prior = TeamReport(
            1, 10, 20, "manager-a", "manager-b", kickoff, kickoff + timedelta(hours=2),
            "4-4-2", frozenset({1}), (), frozenset(), ((1, 90), (2, 0)), 0, 0
        )

    def test_reports_after_deadline_do_not_prove_a_manager_transition(self):
        late = replace(self.prior, fixture_id=2, kickoff=self.prior.kickoff + timedelta(hours=20),
                       manager="manager-b", published_at=self.cutoff)
        self.assertEqual(len(manager_spells([self.prior, late], self.cutoff)), 1)
        earlier = replace(late, published_at=self.cutoff - timedelta(hours=1))
        spells = manager_spells([self.prior, earlier], self.cutoff)
        self.assertEqual([row.manager for row in spells], ["manager-a", "manager-b"])
        self.assertEqual(spells[-1].preceding_manager_observed_at, self.prior.kickoff)

    def test_only_positive_reported_minutes_support_short_turnaround(self):
        fixture = Fixture(3, 15, 10, 20, self.cutoff + timedelta(hours=1))
        report = league_turnarounds([self.prior], [fixture], self.cutoff)
        self.assertEqual(report["sides_with_positive_league_evidence"], 1)
        self.assertEqual(report["positive_short_turnarounds"], [
            {"fixture": 3, "club": 10, "player": 1, "prior_league_minutes": 90, "kickoff_gap_hours": 49}
        ])
