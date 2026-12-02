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
    def weather_forecast(row):
        issue = known(row["issued_at"]) if row.get("issued_at") else None
        received = known(row["received_at"]) if row.get("received_at") else None
        if (issue is None and received is None
                or issue is not None and received is not None and before_deadline(received, issue)):
            raise ValueError("Weather requires a coherent issuance or receipt timestamp")
        return WeatherForecast(**(row | {"issued_at": issue, "received_at": received}))

    weather = tuple(weather_forecast(row) for row in data.get("weather", ()))
    if any(not isfinite(item.temperature_c) or not isfinite(item.wind_kph) or item.wind_kph < 0
           for item in weather):
        raise ValueError("Weather values must be finite with nonnegative wind")
    # Admit records no earlier than the independently verified capture availability.
    return FootballContext(evidence.available_at, appointments, reports, weather)


@dataclass(frozen=True)
class Venue:
    venue_id: str
    latitude: float
    longitude: float


def fixture_venue(payload, evidence, *, season, fixture_id, kickoff, deadline):
    """Return coordinates only from a trusted fixture-to-venue assignment."""
    data = evidence.read(payload, deadline)
    if data["season"] != season or not before_deadline(deadline, kickoff):
        raise ValueError("Venue lookup requires a future fixture in the captured season")
    candidates = []
    for row in data["venues"]:
        if row["fixture_id"] != fixture_id:
            continue
        start = datetime.fromisoformat(row["effective_from"])
        end = datetime.fromisoformat(row["effective_until"]) if row.get("effective_until") else None
        if end is not None and not before_deadline(start, end):
            raise ValueError("Invalid venue effective interval")
        if before_deadline(kickoff, start) or (end is not None and not before_deadline(kickoff, end)):
            continue
        lat, lon = row["latitude"], row["longitude"]
        if (not row["venue_id"] or not isfinite(lat) or not isfinite(lon)
                or not -90 <= lat <= 90 or not -180 <= lon <= 180):
            raise ValueError("Invalid venue coordinates")
        candidates.append(Venue(row["venue_id"], lat, lon))
    if len(candidates) != 1:
        raise ValueError("Fixture requires a unique bound venue for kickoff")
    return candidates[0]
