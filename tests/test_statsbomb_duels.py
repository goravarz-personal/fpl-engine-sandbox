import unittest

from fpl_engine.statsbomb_duels import linked_tackles


class StatsBombDuelsTests(unittest.TestCase):
    def test_requires_reciprocity_same_clock_and_two_opposing_players(self):
        tackle = {"id": "t", "type": {"name": "Duel"}, "duel": {"type": {"name": "Tackle"}},
                  "period": 1, "timestamp": "00:10:01.100", "team": {"id": 1},
                  "player": {"id": 7}, "related_events": ["d"]}
        dispossessed = {"id": "d", "type": {"name": "Dispossessed"}, "period": 1,
                        "timestamp": "00:10:01.100", "team": {"id": 2},
                        "player": {"id": 8}, "related_events": ["t"]}
        self.assertEqual(list(linked_tackles([tackle, dispossessed])), [("t", "d")])
        for change in ({"related_events": []}, {"period": 2}, {"team": {"id": 1}},
                       {"player": {"id": 7}}):
            with self.subTest(change=change):
                self.assertEqual(list(linked_tackles([tackle, dispossessed | change])), [])
