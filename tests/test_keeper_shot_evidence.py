import unittest

from research.tools.keeper_shot_evidence import linked_shots


class LinkedShotTest(unittest.TestCase):
    def test_on_target_and_reciprocal_keeper_links_are_distinct(self):
        match = {"home_team": {"home_team_id": 1}, "away_team": {"away_team_id": 2}}
        lineups = [{"team_id": 1, "lineup": [{"player_id": 10}]},
                   {"team_id": 2, "lineup": [{"player_id": 20}]}]
        shot = {"id": "shot", "team": {"id": 1}, "player": {"id": 10}, "minute": 20,
                "period": 1, "type": {"name": "Shot"}, "shot": {"outcome": {"name": "Saved"}},
                "related_events": ["save"]}
        save = {"id": "save", "team": {"id": 2}, "player": {"id": 20}, "period": 1,
                "type": {"name": "Goal Keeper"}, "goalkeeper": {"type": {"name": "Shot Saved"}},
                "related_events": ["shot"]}
        off = shot | {"id": "off", "shot": {"outcome": {"name": "Saved Off Target"}}}
        counts, links = linked_shots(match, lineups, [shot, off, save])
        self.assertEqual(counts, {"all_shots": 2, "on_target_shot_outcomes": 1})
        self.assertEqual([r["goalkeeper"] for r in links], [20])
        self.assertEqual(linked_shots(match, lineups, [shot, save | {"related_events": []}])[1], [])
