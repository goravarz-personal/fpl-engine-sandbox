"""A fixture-count baseline driven by explicit, point-in-time inputs."""

from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from math import isfinite

HORIZONS = (3, 5, 6, 8)
ROLE_FORM_WEEKS = {"GK": 8, "DEF": 5, "MID": 5, "FWD": 3}


@dataclass(frozen=True)
class Player:
    player_id: int
    club: int
    position: str
    price_tenths: int
    buyable: bool = True
    next_availability: float | None = None


@dataclass(frozen=True)
class Fixture:
    fixture_id: int
    week: int
    home: int
    away: int
    kickoff_at: datetime | None = None
    finished: bool | None = None


@dataclass(frozen=True)
class Observation:
    player_id: int
    position: str
    fixture_id: int
    week: int
    points: int
    available_at: datetime
    appeared: bool | None = None
    events: dict[str, int] | None = None


@dataclass(frozen=True)
class Forecast:
    player: Player
    weekly_points: tuple[float | None, ...]

    @property
    def horizon_points(self) -> dict[int, float | None]:
        return {
            horizon: (
                None if len(self.weekly_points) < horizon or None in self.weekly_points[:horizon]
                else sum(self.weekly_points[:horizon])
            )
            for horizon in HORIZONS
        }


def before_deadline(observed: datetime, deadline: datetime) -> bool:
    if observed.utcoffset() is None or deadline.utcoffset() is None:
        raise ValueError("Availability times and deadlines require explicit time zones")
    return observed < deadline


def forecast(
    *,
    start_week: int,
    deadline: datetime,
    players_captured_at: datetime,
    fixtures_captured_at: datetime,
    players: tuple[Player, ...],
    fixtures: tuple[Fixture, ...],
    covered_weeks: frozenset[int],
    history: tuple[Observation, ...],
    final_week: int = 38,
    forecast_weeks: int = max(HORIZONS),
    prior_fixtures: float = 0,
    availability_cap: bool = False,
    gameweek_form: str | None = None,
) -> tuple[Forecast, ...]:
    """Forecast one season using snapshot eligibility and prior points per fixture.

    The caller supplies players and the fixture schedule from verified captures.
    History must include observed zero-point appearances and nonappearances where
    available. A covered week with no fixture for a club is a blank. Estimates
    with no player or position evidence are missing except in blanks.
    """
    if not (
        before_deadline(players_captured_at, deadline)
        and before_deadline(fixtures_captured_at, deadline)
    ):
        raise ValueError("Player and fixture captures must strictly precede the deadline")
    if not 1 <= start_week <= final_week:
        raise ValueError("Start week lies outside the season")
    if not isfinite(prior_fixtures) or prior_fixtures < 0:
        raise ValueError("Prior fixture weight must be finite and nonnegative")
    if gameweek_form not in (None, "recent_five", "role_windows"):
        raise ValueError("Unsupported Gameweek form")
    if gameweek_form is not None and (prior_fixtures or availability_cap or forecast_weeks != 1):
        raise ValueError("Gameweek form requires an unadjusted immediate forecast")
    if forecast_weeks < 1:
        raise ValueError("Expected at least one forecast week")
    weeks = range(start_week, min(start_week + forecast_weeks, final_week + 1))
    if not set(weeks) <= covered_weeks:
        raise ValueError("Fixture capture must cover the complete forecast horizon")
    if len({player.player_id for player in players}) != len(players):
        raise ValueError("Duplicate player in eligibility snapshot")
    if len({fixture.fixture_id for fixture in fixtures}) != len(fixtures):
        raise ValueError("Duplicate fixture in schedule")

    player_points: dict[int, list[int]] = {}
    position_points: dict[str, list[int]] = {}
    appearances: dict[int, list[bool]] = {}
    gameweek_points = {}
    seen = set()
    for row in history:
        if row.week >= start_week or not before_deadline(row.available_at, deadline):
            continue
        key = (row.player_id, row.fixture_id)
        if key in seen:
            raise ValueError("Duplicate available historical player-fixture")
        seen.add(key)
        player_points.setdefault(row.player_id, []).append(row.points)
        position_points.setdefault(row.position, []).append(row.points)
        if gameweek_form is not None:
            by_week = gameweek_points.setdefault(row.player_id, {})
            by_week[row.week] = by_week.get(row.week, 0) + row.points
        if row.appeared is not None:
            appearances.setdefault(row.player_id, []).append(row.appeared)

    match_counts: dict[tuple[int, int], int] = {}
    for fixture in fixtures:
        for club in (fixture.home, fixture.away):
            key = (club, fixture.week)
            match_counts[key] = match_counts.get(key, 0) + 1

    if gameweek_form is not None and any(
        week == start_week and count > 1 for (_, week), count in match_counts.items()
    ):
        raise ValueError("Immediate Gameweek form trial requires a non-double Gameweek")

    def recent_gameweeks(player_id, window):
        history_by_week = gameweek_points.get(player_id, {})
        return [history_by_week[week] for week in sorted(history_by_week)[-window:]]

    fallback = {}
    if gameweek_form is not None:
        for player in players:
            fallback.setdefault(player.position, []).extend(recent_gameweeks(player.player_id, 5))

    results = []
    for player in players:
        individual = player_points.get(player.player_id)
        position = position_points.get(player.position)
        if individual and position and prior_fixtures:
            rate = (sum(individual) + prior_fixtures * mean(position)) / (len(individual) + prior_fixtures)
        else:
            observations = individual or position
            rate = mean(observations) if observations else None
        if gameweek_form is not None:
            window = ROLE_FORM_WEEKS[player.position] if gameweek_form == "role_windows" else 5
            prior = recent_gameweeks(player.player_id, window) or fallback[player.position]
            rate = mean(prior) if prior else None
        weekly = []
        for week in weeks:
            matches = match_counts.get((player.club, week), 0)
            projection = 0.0 if matches == 0 else None if rate is None else rate * matches
            if availability_cap and week == start_week and matches == 1 and player.next_availability is not None:
                chance = player.next_availability
                if not isfinite(chance) or not 0 <= chance <= 1:
                    raise ValueError("Availability cap must be a probability")
                known = appearances.get(player.player_id, ())
                prior_appearance = mean(known) if known else 1
                if projection is not None and projection > 0 and prior_appearance > chance:
                    projection *= chance / prior_appearance
            weekly.append(projection)
        results.append(Forecast(player, tuple(weekly)))
    return tuple(results)


def limit_to_club_games(forecasts: tuple[Forecast, ...], fixtures: tuple[Fixture, ...],
                        start_week: int, club_games: int) -> tuple[Forecast, ...]:
    """Decline toward positional means beyond the full immediate gameweek."""
    if club_games not in (3, 5):
        raise ValueError("Club-game window must be three or five")
    counts = {}
    for entry in fixtures:
        for club in (entry.home, entry.away):
            key = club, entry.week
            counts[key] = counts.get(key, 0) + 1
    by_role: dict[str, list[float]] = {}
    for item in forecasts:
        for i, points in enumerate(item.weekly_points):
            fixtures_in_week = counts.get((item.player.club, start_week + i), 0)
            if fixtures_in_week and points is not None:
                by_role.setdefault(item.player.position, []).append(points / fixtures_in_week)
                break
    position_means = {role: mean(values) for role, values in by_role.items()}
    adjusted = []
    for item in forecasts:
        points = list(item.weekly_points)
        elapsed = counts.get((item.player.club, start_week), 0)
        for i, score in enumerate(points[1:], 1):
            matches = counts.get((item.player.club, start_week + i), 0)
            included = max(0, min(matches, club_games - elapsed))
            if not included:
                points[i] = 0.0
            elif score is not None:
                rate = score / matches
                prior = position_means.get(item.player.position, rate)
                points[i] = sum(prior + (rate - prior) * 0.825 ** game
                                for game in range(elapsed, elapsed + included))
            elapsed += matches
        adjusted.append(Forecast(item.player, tuple(points)))
    return tuple(adjusted)
