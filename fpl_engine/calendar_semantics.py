"""Explicit FPL assignment and player outcome semantics."""

from collections import Counter
from enum import Enum
from typing import NamedTuple


class FixtureState(str, Enum):
    ASSIGNED = "assigned"
    POSTPONED = "postponed"
    RESCHEDULED = "rescheduled"
    UNKNOWN = "unknown"


class RoundState(str, Enum):
    BLANK = "blank"
    SINGLE = "single"
    DOUBLE = "double"
    MULTIPLE = "multiple"
    UNKNOWN = "unknown"


class PlayerState(str, Enum):
    BLANK = "blank"
    NONAPPEARANCE = "nonappearance"
    APPEARED = "appeared"
    UNKNOWN = "unknown"


class ClubRound(NamedTuple):
    state: RoundState
    fixtures: tuple[int, ...]


def fixture_state(current, previous=None):
    """FPL event is authoritative. Explicit postponement is not guessed."""
    if previous is not None and any(current.get(key) != previous.get(key)
                                    for key in ("id", "team_h", "team_a")):
        raise ValueError("Calendar revisions must match the fixture identity")
    if current.get("postponed") is True:
        return FixtureState.POSTPONED
    if current.get("event") is None or not current.get("kickoff_time"):
        return FixtureState.UNKNOWN
    if previous is not None and (previous.get("postponed") is True
                                 or (previous.get("event") is not None and current["event"] != previous["event"])
                                 or (previous.get("kickoff_time")
                                     and current["kickoff_time"] != previous["kickoff_time"])):
        return FixtureState.RESCHEDULED
    return FixtureState.ASSIGNED


def club_round(rows, club, week, *, covered):
    """Confirm a blank only with explicit coverage and no unresolved fixture."""
    relevant = [row for row in rows if club in (row["team_h"], row["team_a"])]
    scheduled = tuple(sorted(row["id"] for row in relevant
                             if row.get("event") == week and fixture_state(row) == FixtureState.ASSIGNED))
    if len(scheduled) != len(set(scheduled)):
        raise ValueError("Duplicated FPL fixture identity")
    if not covered or any(
        fixture_state(row) in (FixtureState.UNKNOWN, FixtureState.POSTPONED)
        and row.get("event") in (None, week) for row in relevant
    ):
        state = RoundState.UNKNOWN
    else:
        state = {0: RoundState.BLANK, 1: RoundState.SINGLE,
                 2: RoundState.DOUBLE}.get(len(scheduled), RoundState.MULTIPLE)
    return ClubRound(state, scheduled)


def player_state(round_state, *, appeared=None, checked=False):
    if round_state == RoundState.BLANK:
        if checked and appeared is True:
            raise ValueError("Appearance conflicts with the confirmed club blank")
        return PlayerState.BLANK
    if checked and appeared is True:
        return PlayerState.APPEARED
    if checked and appeared is False:
        return PlayerState.NONAPPEARANCE
    return PlayerState.UNKNOWN


def complete_final_calendar(teams, rows):
    """Validate the full official FPL calendar before defining structural blanks."""
    pairs = {(home, away) for home in teams for away in teams if home != away}
    if (len(teams) != 20 or len(set(teams.values())) != 20 or len(rows) != len(pairs)
            or {(row["team_h"], row["team_a"]) for row in rows} != pairs
            or len({row["id"] for row in rows}) != len(rows)
            or any(row.get("event") not in range(1, 39) or row.get("finished") is not True
                   or fixture_state(row) != FixtureState.ASSIGNED for row in rows)):
        raise ValueError("Structural blank evidence requires a complete finalized FPL season")
    calendar = {name: Counter() for name in teams.values()}
    for row in rows:
        for club in (row["team_h"], row["team_a"]):
            calendar[teams[club]][row["event"]] += 1
    return calendar
