"""Build point-in-time football features from published source records."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import mean

from fpl_engine.forecast import before_deadline


@dataclass(frozen=True)
class Appointment:
    club: int
    manager: str
    effective_at: datetime
    published_at: datetime
    appointment_id: str | None = None
    withdrawn: bool = False


@dataclass(frozen=True)
class TeamReport:
    fixture_id: int
    club: int
    opponent: int
    manager: str
    opposing_manager: str
    kickoff: datetime
    published_at: datetime
    formation: str
    starters: frozenset[int]
    substitute_minutes: tuple[tuple[int, int], ...]
    opposition_players: frozenset[int]
    player_minutes: tuple[tuple[int, int], ...]
    goals: int
    goals_against: int


@dataclass(frozen=True)
class WeatherForecast:
    fixture_id: int
    issued_at: datetime | None
    temperature_c: float
    wind_kph: float
    received_at: datetime | None = None

    @property
    def available_at(self):
        return self.received_at or self.issued_at


@dataclass(frozen=True)
class FootballFeatures:
    manager: str | None
    opposing_manager: str | None
    manager_matches: int
    manager_head_to_head: int
    manager_head_to_head_points: float | None
    formation: str | None
    starts_fraction: float | None
    mean_substitute_minutes: float | None
    opponent_minutes: int
    opposing_player_minutes: int | None
    hours_since_played: float | None
    minutes_last_seven_days: int
    weather: WeatherForecast | None
    observed_appearances: int = 0
    observed_start_fraction: float | None = None
    observed_substitution_times: int = 0


def known_appointments(appointments, deadline):
    """Resolve published corrections before applying the effective-date filter."""
    versions = {}
    for row in sorted(appointments, key=lambda item: item.published_at):
        if not before_deadline(row.published_at, deadline):
            continue
        if row.withdrawn and not row.appointment_id:
            raise ValueError("A withdrawal requires an appointment identifier")
        identity = ((row.club, row.appointment_id) if row.appointment_id is not None
                    else (row.club, row.effective_at))
        previous = versions.get(identity)
        if previous is not None and previous.published_at == row.published_at and previous != row:
            raise ValueError("Conflicting appointment versions have the same publication time")
        versions[identity] = row
    return tuple(row for row in versions.values()
                 if not row.withdrawn and before_deadline(row.effective_at, deadline))


def published_reports(reports, deadline, *, exclude_fixture=None):
    """Keep the latest report version strictly available at the origin."""
    published = [
        report for report in reports
        if report.fixture_id != exclude_fixture
        and before_deadline(report.published_at, deadline)
        and before_deadline(report.kickoff, report.published_at)
    ]
    versions = {}
    for report in sorted(published, key=lambda row: row.published_at):
        versions[report.fixture_id, report.club] = report
    return tuple(versions.values())


def build_features(
    *, deadline: datetime, kickoff: datetime, club: int, opponent: int, player: int,
    fixture_id: int, opposing_player: int | None, appointments: tuple[Appointment, ...],
    reports: tuple[TeamReport, ...], weather: tuple[WeatherForecast, ...],
) -> FootballFeatures:
    """Use reports published before the deadline and weather forecasts for this fixture."""
    if not before_deadline(deadline, kickoff):
        raise ValueError("Target kickoff must follow the deadline")
    known = known_appointments(appointments, deadline)

    past = published_reports(reports, deadline, exclude_fixture=fixture_id)

    def manager_for(club_id):
        changes = [row for row in known if row.club == club_id]
        if changes:
            return max(changes, key=lambda row: (row.effective_at, row.published_at)).manager
        # Historical lineup sheets identify the last observed manager, not an appointment.
        latest = max((row for row in past if row.club == club_id),
                     key=lambda row: row.kickoff, default=None)
        return latest.manager if latest is not None else None

    manager, other = manager_for(club), manager_for(opponent)
    team = [report for report in past if report.club == club]
    tenure = [report for report in team if report.manager == manager]
    head_to_head = [report for report in tenure if report.opposing_manager == other]
    recent = max(tenure, key=lambda report: report.kickoff, default=None)
    # Player history can include matches with an earlier club.
    played = [(report, dict(report.player_minutes)[player]) for report in past
              if dict(report.player_minutes).get(player, 0) > 0]
    latest = max((report.kickoff for report, _ in played), default=None)
    observed = [report for report in tenure if dict(report.player_minutes).get(player, 0) > 0]
    substitutions = [
        minute for report in tenure
        for substitute, minute in report.substitute_minutes if substitute == player
    ]
    forecasts = [
        item for item in weather if item.fixture_id == fixture_id
        and item.available_at is not None and before_deadline(item.available_at, deadline)
    ]
    return FootballFeatures(
        manager, other, len(tenure), len(head_to_head),
        mean(3 if row.goals > row.goals_against else int(row.goals == row.goals_against)
             for row in head_to_head) if head_to_head else None,
        recent.formation if recent else None,
        mean(player in row.starters for row in tenure) if tenure else None,
        mean(substitutions) if substitutions else None,
        sum(minutes for report, minutes in played if report.opponent == opponent),
        sum(minutes for report, minutes in played if opposing_player in report.opposition_players)
        if opposing_player is not None else None,
        (kickoff - latest).total_seconds() / 3600 if latest else None,
        sum(minutes for report, minutes in played if kickoff - report.kickoff <= timedelta(days=7)),
        max(forecasts, key=lambda item: item.available_at, default=None),
        len(observed),
        mean(player in row.starters for row in observed) if observed else None,
        len(substitutions),
    )


FOOTBALL_FEATURE_NAMES = (
    "manager_matches", "manager_head_to_head", "manager_head_to_head_points",
    "starts_fraction", "mean_substitute_minutes", "opponent_minutes",
    "opposing_player_minutes", "hours_since_played", "minutes_last_seven_days",
    "temperature_c", "wind_kph",
)


def model_features(context: FootballFeatures) -> tuple[float, ...]:
    """Encode numeric context in a stable order, preserving unknowns as NaN."""
    values = [getattr(context, name) for name in FOOTBALL_FEATURE_NAMES[:-2]]
    values.extend((context.weather.temperature_c, context.weather.wind_kph)
                  if context.weather is not None else (None, None))
    return tuple(float(value) if value is not None else float("nan") for value in values)


def official_fixture_load(snapshot, club: int) -> tuple[float | None, int | None]:
    """Hours since a confirmed league kickoff and scheduled matches over seven days."""
    if not before_deadline(snapshot.fixtures_captured_at, snapshot.deadline):
        raise ValueError("Fixture load requires a predeadline schedule")
    rows = [match for match in snapshot.fixtures if club in (match.home, match.away)]
    target = [match for match in rows if match.week == snapshot.week]
    if not target or any(match.kickoff_at is None for match in target):
        return None, None
    start = min(match.kickoff_at for match in target)
    if not before_deadline(snapshot.deadline, start):
        raise ValueError("Target fixture kickoff must follow the deadline")
    previous = [match.kickoff_at for match in rows if match.finished is True
                and match.kickoff_at is not None
                and before_deadline(match.kickoff_at, snapshot.fixtures_captured_at)]
    rest = (start - max(previous)).total_seconds() / 3600 if previous else None
    cutoff = start + timedelta(days=7)
    upcoming = [match for match in rows if match.week >= snapshot.week]
    scheduled = None if any(match.kickoff_at is None for match in upcoming) else sum(
        start <= match.kickoff_at < cutoff for match in upcoming
    )
    return rest, scheduled
