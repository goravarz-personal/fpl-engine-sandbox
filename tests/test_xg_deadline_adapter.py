from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Player
from research.tools.xg_deadline_adapter import variant


class XGDeadlineAdapterTests(unittest.TestCase):
    def test_missing_old_evidence_falls_back_to_champion(self):
        player = Player(1, 1, "MID", 50)
        history = {week: [SimpleNamespace(fixture_id=week, points=2)] for week in range(1, 7)}
        rows = {(1, week): {"position": "MID", "minutes": 90, "total_points": 2,
                            "goals_scored": 0, "expected_goals": 0} for week in history}
        self.assertEqual(variant(player, 2, history, rows), (2, "supported"))
        rows[1, 1]["expected_goals"] = 1
        self.assertGreater(variant(player, 2, history, rows)[0], 2)
        rows[1, 1]["total_points"] = 3
        self.assertEqual(variant(player, 2, history, rows), (2, "incomplete_fixture_labels"))
        del rows[1, 1]
        self.assertEqual(variant(player, 2, history, rows), (2, "incomplete_fixture_labels"))
