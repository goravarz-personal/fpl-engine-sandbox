from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.football import TeamReport
from fpl_engine.tactical_interactions import interactions


class TacticalInteractionsTests(unittest.TestCase):
    def test_requires_reciprocal_predeadline_observations_and_keeps_missing(self):
        deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
        kickoff = deadline - timedelta(days=1)
        left = TeamReport(1, 1, 2, "A", "B", kickoff, kickoff + timedelta(hours=3),
                          "4-3-3", frozenset(), (), frozenset(), (), 1, 0)
        right = replace(left, club=2, opponent=1, manager="B", opposing_manager="A",
                        formation="4-4-2")
        late = replace(right, formation="3-4-3", published_at=deadline)
        unpaired = replace(left, fixture_id=2, opposing_manager="C")
        actual = interactions((left, right, late, unpaired), deadline)
        self.assertEqual(actual[0]["formation_pairs"], [
            {"formation": "4-3-3", "opposition_formation": "4-4-2", "matches": 1},
        ])
        self.assertEqual(actual[1]["observed_reports"], 1)
        self.assertIsNone(actual[1]["formation_pairs"])
