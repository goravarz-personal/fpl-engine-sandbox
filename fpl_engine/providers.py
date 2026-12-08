"""Public structured football and forecast weather capture adapters."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.live import MAX_PAYLOAD, NoRedirect
from fpl_engine.official import API
from fpl_engine.settlement import archived_snapshot, json_bytes

LEAGUE = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api/"
METEO = "https://api.open-meteo.com/v1/forecast"


def fetch_json(client, url, deadline):
    if not before_deadline(datetime.now(timezone.utc), deadline):
        raise ValueError("Context capture deadline has passed")
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    with client.open(request, timeout=20) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("Context provider did not return JSON")
        raw = response.read(MAX_PAYLOAD + 1)
        server_date = response.headers.get("Date")
    received = datetime.now(timezone.utc)
    if len(raw) > MAX_PAYLOAD or not before_deadline(received, deadline):
        raise ValueError("Context response exceeded its size limit or deadline")
    return raw, {"source": url, "sha256": sha256(raw).hexdigest(),
                 "received_at": received.isoformat(), "http_date": server_date}


def write_capture(path, captures, context, *, mapping=None):
    path.mkdir()
    metadata = {}
    for name, (raw, receipt) in captures.items():
        (path / f"{name}.json").write_bytes(raw)
        metadata[name] = receipt
    payload = json_bytes(context)
    (path / "context.json").write_bytes(payload)
    latest = max(datetime.fromisoformat(receipt["received_at"]) for receipt in metadata.values())
    result = {"context_sha256": sha256(payload).hexdigest(), "available_at": latest.isoformat(),
              "receipts": metadata}
    if mapping is not None:
        result["mapping"] = mapping
    (path / "evidence.json").write_bytes(json_bytes(result))
    return result


def structured_match(artifact: Path, fixture_id: int, deadline: datetime, output: Path):
    """Capture settled match context for future deadlines using official ID joins."""
    _, digest, snapshot = archived_snapshot(artifact)
    with ZipFile(artifact / "captures.zip") as archive:
        bootstrap = json.loads(archive.read("raw_bootstrap.json"))
        rows = json.loads(archive.read("raw_fixtures.json"))
        match = next((row for row in rows if row["id"] == fixture_id), None)
        if match is None or not match["finished"]:
            raise ValueError("Structured context requires a settled official FPL fixture")
        old = json.loads(archive.read(f"raw_event_{match['event']}.json"))
    return _structured_receipts(snapshot.season, match, bootstrap, old, deadline, output,
                                {"recommendation_sha256": digest})


def structured_from_source(archive, digest, fixture_id, receipt_cutoff, output):
    """Collect new context from an older checked market without backdating it."""
    snapshot, captures = read_input_archive(archive, digest)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    matches = [row for row in json.loads(captures["raw_fixtures"][0]) if row["id"] == fixture_id]
    if len(matches) != 1:
        raise ValueError("Historical fixture identity is absent or ambiguous")
    match, = matches
    week = match["event"]
    checked = next((row for row in bootstrap["events"] if row["id"] == week), None)
    if (week is None or week >= snapshot.week or match["finished"] is not True
            or not checked or not checked["finished"] or not checked["data_checked"]
            or f"raw_event_{week}" not in captures):
        raise ValueError("Historical context requires checked official fixture outcomes")
    sources = {"raw_bootstrap": "bootstrap-static/", "raw_fixtures": "fixtures/",
               f"raw_event_{week}": f"event/{week}/live/"}
    if any(captures[name][1].source != API + endpoint for name, endpoint in sources.items()):
        raise ValueError("Historical match receipts do not match the official endpoint")
    past = json.loads(captures[f"raw_event_{week}"][0])
    return _structured_receipts(snapshot.season, match, bootstrap, past, receipt_cutoff, output,
                                {"input_sha256": digest})


def structured_from_settlement(archive, digest, receipts, fixture_id, receipt_cutoff, output):
    """Collect checked target-round context for later origins only."""
    snapshot, captured = read_input_archive(archive, digest)
    checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
    old = next((row for row in snapshot.fixtures if row.fixture_id == fixture_id
                and row.week == snapshot.week), None)
    matches = [row for row in json.loads(receipts["fixtures"][0]) if row["id"] == fixture_id]
    if old is None or len(matches) != 1:
        raise ValueError("Checked fixture requires one original and one official identity")
    match, = matches
    kickoff = datetime.fromisoformat(match["kickoff_time"]) if match["kickoff_time"] else None
    if (match["event"] != snapshot.week or (match["team_h"], match["team_a"]) != (old.home, old.away)
            or match["finished"] is not True or kickoff is None
            or not before_deadline(snapshot.deadline, kickoff)
            or not before_deadline(kickoff, receipts["event"][1].available_at)):
        raise ValueError("Checked fixture assignment or completion disagrees")
    bootstrap = json.loads(captured["raw_bootstrap"][0])
    event = json.loads(receipts["event"][0])
    return _structured_receipts(snapshot.season, match, bootstrap, event, receipt_cutoff, output,
                                {"input_sha256": digest, "checked_event_sha256": receipts["event"][1].digest,
                                 "checked_fixtures_sha256": receipts["fixtures"][1].digest})


def _structured_receipts(season, match, bootstrap, past, deadline, output, identity):
    code = int(match["code"])
    client = build_opener(NoRedirect())
    captures = {key: fetch_json(client, LEAGUE + route, deadline) for key, route in {
        "match": f"v2/matches/{code}", "lineups": f"v3/matches/{code}/lineups",
        "events": f"v1/matches/{code}/events",
    }.items()}
    data = {key: json.loads(raw) for key, (raw, _) in captures.items()}
    context = normalize_match(bootstrap, match, past, data, max(
        datetime.fromisoformat(receipt["received_at"]) for _, receipt in captures.values()
    ))
    return write_capture(output, captures, {"season": season, "reports": context},
                         mapping={**identity, "fixture_id": match["id"],
                                  "provider_match_code": code})


def normalize_match(bootstrap, match, archived_event, data, received):
    summary, lineups, events = (data[key] for key in ("match", "lineups", "events"))
    kickoff = datetime.fromisoformat(match["kickoff_time"])
    external = datetime.fromisoformat(summary["kickoff"]).replace(
        tzinfo=ZoneInfo(summary["kickoffTimezoneString"]),
    )
    if (int(summary["matchId"]) != match["code"] or summary["period"] != "FullTime"
            or kickoff != external or not before_deadline(kickoff, received)):
        raise ValueError("Structured match identity, kickoff or full-time status disagrees")
    teams = {row["id"]: str(row["code"]) for row in bootstrap["teams"]}
    players = {str(row["code"]): row["id"] for row in bootstrap["elements"]}
    minutes = {
        row["id"]: field["value"] for row in archived_event["elements"] for item in row["explain"]
        if item["fixture"] == match["id"]
        for field in item["stats"] if field["identifier"] == "minutes"
    }
    managers = {}
    for side, short in (("home", "h"), ("away", "a")):
        team, sheet = summary[f"{side}Team"], lineups[f"{side}_team"]
        if (str(team["id"]) != teams[match[f"team_{short}"]]
                or str(sheet["teamId"]) != str(team["id"])
                or team["score"] != match[f"team_{short}_score"]):
            raise ValueError("Structured team or result disagrees with FPL")
        managers[side] = [item["id"] for item in sheet["managers"] if item["type"] == "Manager"]
        if len(managers[side]) != 1:
            raise ValueError("Structured match requires one manager per team")

    reports = []
    for side, other, short, opposite in (("home", "away", "h", "a"), ("away", "home", "a", "h")):
        formation = lineups[f"{side}_team"]["formation"]

        def mapped(values):
            return sorted(players[key] for key in set(values) if key in players)

        starters = [player for line in formation["lineup"] for player in line]
        if len(set(starters)) != 11 or not formation["formation"]:
            raise ValueError("Structured lineup requires eleven starters and formation")
        subs = events[f"{side}Team"]["subs"]
        substitution_minutes = []
        for row in subs:
            value = row["time"]
            if row["playerOnId"] in players and re.fullmatch(r"\d+(?:\+\d+)?", value):
                substitution_minutes.append([players[row["playerOnId"]], sum(map(int, value.split("+")))])
        own_ids = mapped(starters + [row["playerOnId"] for row in subs])
        opposition_ids = mapped([row["id"] for row in lineups[f"{other}_team"]["players"]])
        reports.append({
            "fixture_id": match["id"], "club": match[f"team_{short}"],
            "opponent": match[f"team_{opposite}"], "manager": managers[side][0],
            "opposing_manager": managers[other][0], "kickoff": kickoff.isoformat(),
            "published_at": received.isoformat(), "formation": formation["formation"],
            "starters": mapped(starters), "substitute_minutes": substitution_minutes,
            "opposition_players": [identifier for identifier in opposition_ids if minutes.get(identifier, 0) > 0],
            "player_minutes": [[identifier, minutes[identifier]] for identifier in own_ids if identifier in minutes],
            "goals": match[f"team_{short}_score"], "goals_against": match[f"team_{opposite}_score"],
        })
    return reports


def weather_capture(artifact, fixture_id, deadline, latitude, longitude, venue_source, output, *,
                    venue_receipt=None):
    """Capture weather for a verified venue and a specific scheduled fixture hour."""
    _, digest, snapshot = archived_snapshot(artifact)
    fixture = next((row for row in snapshot.fixtures if row.fixture_id == fixture_id), None)
    if fixture is None:
        raise ValueError("Weather requires a captured fixture")
    kickoff = fixture.kickoff_at
    if kickoff is None:
        with ZipFile(artifact / "captures.zip") as archive:
            rows = json.loads(archive.read("raw_fixtures.json"))
        raw = next((row for row in rows if row["id"] == fixture_id), None)
        if raw is not None and raw["event"] == fixture.week and raw["kickoff_time"]:
            kickoff = datetime.fromisoformat(raw["kickoff_time"])
    if kickoff is None or kickoff.utcoffset() is None:
        raise ValueError("Weather requires a fixture with a known kickoff")
    kickoff = kickoff.astimezone(timezone.utc)
    if not before_deadline(deadline, kickoff):
        raise ValueError("Weather kickoff must follow the model deadline")
    if (not isfinite(latitude) or not isfinite(longitude) or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180 or not venue_source.startswith("https://")):
        raise ValueError("Weather requires validated venue coordinates and an HTTPS source")
    venue_mapping = {"venue_source": venue_source, "latitude": latitude, "longitude": longitude}
    if venue_receipt is not None:
        from fpl_engine.context_inputs import fixture_venue

        payload, evidence = venue_receipt
        venue = fixture_venue(payload, evidence, season=snapshot.season,
                              fixture_id=fixture_id, kickoff=kickoff, deadline=deadline)
        if (venue.latitude, venue.longitude, evidence.source) != (latitude, longitude, venue_source):
            raise ValueError("Weather request disagrees with bound venue evidence")
        venue_mapping.update(venue_id=venue.venue_id, venue_receipt_sha256=evidence.digest)
    day = kickoff.date().isoformat()
    url = METEO + "?" + urlencode({
        "latitude": latitude, "longitude": longitude, "start_date": day, "end_date": day,
        "hourly": "temperature_2m,wind_speed_10m", "timezone": "UTC",
    })
    raw, receipt = fetch_json(build_opener(NoRedirect()), url, deadline)
    weather = weather_row(json.loads(raw), fixture_id, kickoff, receipt["received_at"])
    return write_capture(output, {"weather": (raw, receipt)}, {"season": snapshot.season, "weather": [weather]},
                         mapping={"recommendation_sha256": digest, "fixture_id": fixture_id,
                                  **venue_mapping})


def weather_row(data, fixture_id, kickoff, received_at):
    units = data["hourly_units"]
    if (data["utc_offset_seconds"] != 0 or units["temperature_2m"] != "°C"
            or units["wind_speed_10m"] != "km/h"):
        raise ValueError("Unexpected Open-Meteo timezone or units")
    series = data["hourly"]
    hour = kickoff.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00")
    if series["time"].count(hour) != 1:
        raise ValueError("Weather response does not uniquely cover the kickoff hour")
    index = series["time"].index(hour)
    temperature, wind = series["temperature_2m"][index], series["wind_speed_10m"][index]
    if temperature is None or wind is None or not isfinite(temperature) or not isfinite(wind) or wind < 0:
        raise ValueError("Missing or invalid kickoff weather")
    # The endpoint does not expose a run issue time. Receipt bounds availability conservatively.
    return {"fixture_id": fixture_id, "issued_at": None, "received_at": received_at,
            "temperature_c": temperature, "wind_kph": wind}
