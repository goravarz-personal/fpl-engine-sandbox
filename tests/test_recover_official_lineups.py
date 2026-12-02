import pytest

from research.tools.recover_official_lineups import extract


def team(code, first):
    players = [str(i) for i in range(first, first + 11)]
    return {
        "teamId": code,
        "players": [{"id": player} for player in players],
        "formation": {"teamId": str(code), "lineup": [players[:1], players[1:5], players[5:]]},
        "managers": [{"id": "50", "type": "Manager"}],
    }


def test_preserve_nonjoins_and_provider_observations():
    found = extract({"home_team": team(1, 1), "away_team": team(2, 12)}, {p: p + 100 for p in range(1, 22)})
    assert found["home_team"]["formation_lines"] == [1, 4, 6]
    assert found["home_team"]["fpl_starters"] == list(range(101, 112))
    assert found["away_team"]["unmapped_starters"] == [22]
    assert found["away_team"]["manager_ids"] == [50]


def test_shared_starter_invalidates_fixture():
    with pytest.raises(ValueError, match="away_team"):
        extract({"home_team": team(1, 1), "away_team": team(2, 11)}, {})
