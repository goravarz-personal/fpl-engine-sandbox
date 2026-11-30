"""Construct event training rows from retained deadline inputs and later labels."""

from statistics import mean

from fpl_engine.context_inputs import FootballContext
from fpl_engine.football import build_features, model_features, official_fixture_load
from fpl_engine.forecast import Observation, before_deadline
from fpl_engine.models import EventRow

FEATURE_NAMES = ("home", "hours_since_confirmed_league_kickoff", "league_matches_in_seven_days",
                 "prior_fixture_points_mean", "prior_fixture_appearance_mean")


def event_row(snapshot, outcome: Observation, *, context: FootballContext | None = None) -> EventRow:
    """Join a finalized fixture label to the matching original deadline snapshot."""
    if outcome.week != snapshot.week or not before_deadline(snapshot.deadline, outcome.available_at):
        raise ValueError("Event label must match the target gameweek and postdate its deadline")
    if not (
        before_deadline(snapshot.players_captured_at, snapshot.deadline)
        and before_deadline(snapshot.fixtures_captured_at, snapshot.deadline)
    ):
        raise ValueError("Event features require deadline-verified player and fixture captures")
    players = [player for player in snapshot.players if player.player_id == outcome.player_id]
    fixtures = [fixture for fixture in snapshot.fixtures
                if fixture.fixture_id == outcome.fixture_id and fixture.week == snapshot.week]
    if len(players) != 1 or len(fixtures) != 1 or players[0].club not in (fixtures[0].home, fixtures[0].away):
        raise ValueError("Event label does not match one eligible player and scheduled fixture")
    player, fixture = players[0], fixtures[0]
    if fixture.kickoff_at is not None and not before_deadline(fixture.kickoff_at, outcome.available_at):
        raise ValueError("Event label availability must follow its scheduled kickoff")
    rest, congestion = official_fixture_load(snapshot, player.club)
    prior = [
        row for row in snapshot.history if row.player_id == player.player_id
        and row.week < snapshot.week and before_deadline(row.available_at, snapshot.deadline)
    ]
    availability = max(
        [snapshot.players_captured_at, snapshot.fixtures_captured_at]
        + [row.available_at for row in prior]
    )
    appeared = [row.appeared for row in prior if row.appeared is not None]
    values = (
        float(fixture.home == player.club), rest, congestion,
        mean(row.points for row in prior) if prior else None,
        mean(appeared) if appeared else None,
    )
    if context is not None:
        if fixture.kickoff_at is None or not before_deadline(context.available_at, snapshot.deadline):
            raise ValueError("Football context requires an admissible capture and known kickoff")
        opponent = fixture.away if fixture.home == player.club else fixture.home
        validated = build_features(
            deadline=snapshot.deadline, kickoff=fixture.kickoff_at, club=player.club, opponent=opponent,
            player=player.player_id, fixture_id=fixture.fixture_id, opposing_player=None,
            appointments=context.appointments, reports=context.reports, weather=context.weather,
        )
        values += model_features(validated)
        availability = max(availability, context.available_at)
    targets = dict(outcome.events or {})
    targets["fpl_points"] = outcome.points
    if outcome.appeared is not None:
        targets["appeared"] = float(outcome.appeared)
    return EventRow(
        player.position, tuple(float(value) if value is not None else float("nan") for value in values),
        availability, snapshot.deadline, outcome.available_at, targets,
    )
