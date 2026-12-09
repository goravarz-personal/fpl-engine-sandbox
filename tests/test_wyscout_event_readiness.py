from unittest import TestCase

from research.tools.wyscout_event_readiness import MATCH, coverage


class WyscoutReadinessTests(TestCase):
    def test_player_team_identity_and_unattributed_events(self):
        row = {"id": 1, "matchId": MATCH, "teamId": 10, "playerId": 5,
               "eventName": "Shot", "subEventName": "Shot"}
        feed = {"teams": {"10": {}, "20": {}},
                "players": {"10": [{"playerId": 5}], "20": [{"playerId": 6}]},
                "events": [row, row | {"id": 2, "playerId": 0}]}
        self.assertEqual(coverage(feed)["coverage"], {"attributed": 1, "shot": 1, "unattributed": 1})
        for changed in ({"matchId": MATCH + 1}, {"playerId": 6}, {"id": 1}):
            with self.assertRaises(ValueError):
                coverage(feed | {"events": [row, row | {"id": 2} | changed]})
