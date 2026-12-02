import unittest

from research.tools.recover_official_lineups import extract


def team(code, first):
    players = [str(i) for i in range(first, first + 11)]
    return {
        "teamId": code,
        "players": [{"id": player} for player in players],
        "formation": {"teamId": str(code), "lineup": [players[:1], players[1:5], players[5:]]},
        "managers": [{"id": "50", "type": "Manager"}],
    }


class OfficialLineupRecoveryTests(unittest.TestCase):
    def test_preserve_nonjoins_and_provider_observations(self):
        found = extract({"home_team": team(1, 1), "away_team": team(2, 12)}, {p: p + 100 for p in range(1, 22)})
        self.assertEqual(found["home_team"]["formation_lines"], [1, 4, 6])
        self.assertEqual(found["home_team"]["fpl_starters"], list(range(101, 112)))
        self.assertEqual(found["away_team"]["unmapped_starters"], [22])
        self.assertEqual(found["away_team"]["manager_ids"], [50])


    def test_shared_starter_invalidates_fixture(self):
        with self.assertRaisesRegex(ValueError, "away_team"):
            extract({"home_team": team(1, 1), "away_team": team(2, 11)}, {})
