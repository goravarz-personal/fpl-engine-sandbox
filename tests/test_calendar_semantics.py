import unittest

from fpl_engine.calendar_semantics import ClubRound, FixtureState, PlayerState, RoundState, club_round, fixture_state, player_state


class CalendarSemanticsTests(unittest.TestCase):
    def test_uses_fpl_event_when_league_matchweek_is_unchanged(self):
        old = {"id": 162, "team_h": 3, "team_a": 12, "event": 17,
               "matchWeek": 17, "kickoff_time": "2023-12-16T15:00:00Z"}
        postponed = old | {"event": None, "kickoff_time": None, "postponed": True}
        unknown = old | {"event": None, "kickoff_time": None}
        replay = old | {"event": 28, "kickoff_time": "2024-03-13T19:30:00Z"}
        other = replay | {"id": 200, "team_a": 11}
        self.assertEqual(fixture_state(postponed, old), FixtureState.POSTPONED)
        self.assertEqual(fixture_state(unknown, old), FixtureState.UNKNOWN)
        self.assertEqual(fixture_state(replay, old), FixtureState.RESCHEDULED)
        self.assertEqual(club_round([postponed], 3, 17, covered=True).state, RoundState.UNKNOWN)
        self.assertEqual(club_round([replay], 3, 17, covered=False).state, RoundState.UNKNOWN)
        self.assertEqual(club_round([replay], 3, 17, covered=True), ClubRound(RoundState.BLANK, ()))
        self.assertEqual(club_round([replay, other], 3, 28, covered=True),
                         ClubRound(RoundState.DOUBLE, (162, 200)))

    def test_player_missing_label_is_not_nonappearance(self):
        self.assertEqual(player_state(RoundState.SINGLE), PlayerState.UNKNOWN)
        self.assertEqual(player_state(RoundState.DOUBLE, appeared=False, checked=False), PlayerState.UNKNOWN)
        self.assertEqual(player_state(RoundState.SINGLE, appeared=False, checked=True), PlayerState.NONAPPEARANCE)
        self.assertEqual(player_state(RoundState.BLANK), PlayerState.BLANK)
        self.assertEqual(player_state(RoundState.DOUBLE, appeared=True, checked=True), PlayerState.APPEARED)
