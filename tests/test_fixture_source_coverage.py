from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Fixture, Player
from research.tools.fixture_source_coverage import summarize


class FixtureSourceCoverageTests(unittest.TestCase):
    def test_keeps_unmodeled_scheduled_players_in_denominator(self):
        deadline = datetime(2026, 12, 7, tzinfo=timezone.utc)
        snapshot = SimpleNamespace(
            week=14, deadline=deadline,
            fixtures=(Fixture(1, 14, 1, 2, deadline + timedelta(hours=1)), Fixture(2, 15, 1, 2, None)),
            players=(Player(1, 1, "GK", 50), Player(2, 2, "GK", 45), Player(3, 1, "DEF", 45)),
        )
        report = {"week": 14, "sources": {}, "eligible_linked_appearances": 0, "vectors": {
            1: {"next_fixtures": [{"fixture_id": 1, "component_points": 0.0}]},
            3: {"outfield_fixtures": [{"fixture_id": 1, "total_points": None}]},
        }}
        coverage = summarize(report, snapshot)["coverage"]
        self.assertEqual(coverage["next_fixtures"]["fixtures"], {
            1: {"rows": 1, "scored": 1, "scheduled_players": 2},
        })
        self.assertEqual(coverage["next_fixtures"]["unscored_slot_reasons"],
                         {"missing_component_preview": 1})
        self.assertEqual(coverage["outfield_fixtures"]["scored"], 0)
        for row in coverage.values():
            self.assertEqual(sum(row["unscored_slot_reasons"].values()) + row["scored"],
                             row["scheduled_players"])
