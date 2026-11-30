"""Normalize externally verified football context captures."""

from dataclasses import dataclass
from datetime import datetime
from math import isfinite

from fpl_engine.football import Appointment, TeamReport, WeatherForecast
from fpl_engine.forecast import before_deadline
from fpl_engine.snapshots import CaptureEvidence


@dataclass(frozen=True)
class FootballContext:
    available_at: datetime
    appointments: tuple[Appointment, ...]
    reports: tuple[TeamReport, ...]
    weather: tuple[WeatherForecast, ...]


def load_context(payload: bytes, evidence: CaptureEvidence, *, season: str, deadline: datetime) -> FootballContext:
    """Require a separate evidence receipt for context used in training or prediction."""
    data = evidence.read(payload, deadline)
    if data["season"] != season:
        raise ValueError("Football context season mismatch")

    def timestamp(value):
        date = datetime.fromisoformat(value)
        if date.utcoffset() is None:
            raise ValueError("Football context time requires an explicit UTC offset")
        return date

    def known(value):
        date = timestamp(value)
        if before_deadline(evidence.captured_at, date):
            raise ValueError("Context claims publication after its capture")
        return date

    appointments = tuple(Appointment(**{
        **row, "effective_at": timestamp(row["effective_at"]),
        "published_at": known(row["published_at"]),
    }) for row in data.get("appointments", ()))
    reports = tuple(TeamReport(**{
        **row, "kickoff": timestamp(row["kickoff"]), "published_at": known(row["published_at"]),
        "starters": frozenset(row["starters"]),
        "substitute_minutes": tuple(map(tuple, row["substitute_minutes"])),
        "opposition_players": frozenset(row["opposition_players"]),
        "player_minutes": tuple(map(tuple, row["player_minutes"])),
    }) for row in data.get("reports", ()))
    weather = tuple(WeatherForecast(**{**row, "issued_at": known(row["issued_at"])})
                    for row in data.get("weather", ()))
    if any(not isfinite(item.temperature_c) or not isfinite(item.wind_kph) or item.wind_kph < 0
           for item in weather):
        raise ValueError("Weather values must be finite with nonnegative wind")
    # Admit records no earlier than the independently verified capture availability.
    return FootballContext(evidence.available_at, appointments, reports, weather)
