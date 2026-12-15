from unittest import TestCase

from research.tools.wyscout_fpl_crosswalk import candidate_links


class WyscoutCrosswalkTests(TestCase):
    def test_exact_name_requires_same_side_and_positive_minutes(self):
        person = {"playerId": 9, "player": {"firstName": "Chris", "lastName": "Löwe"}}
        events = {"events": [{"teamId": 1673, "playerId": 9}],
                  "players": {"1673": [person], "1625": []}}
        row = {"kickoff_time": "2017-11-26T16:00:00Z", "team_h_score": "1", "team_a_score": "2",
               "fixture": "122", "name": "Chris_Lowe", "was_home": "True", "minutes": "90", "element": "165"}
        self.assertEqual(candidate_links(events, [row])["exact_name_side_positive_minutes"], {9: 165})
        self.assertEqual(candidate_links(events, [row | {"minutes": "0"}])["unmatched_provider_players"], [9])
        self.assertEqual(candidate_links(events, [row, row | {"element": "166"}])
                         ["ambiguous_provider_players"], [9])
