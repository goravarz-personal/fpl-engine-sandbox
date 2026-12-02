"""Capture a prospective fixture ground and receipt-dated kickoff weather."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import build_opener
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from fpl_engine.live import NoRedirect
from fpl_engine.providers import LEAGUE, fetch_json, weather_capture
from fpl_engine.settlement import archived_snapshot, json_bytes
from fpl_engine.snapshots import CaptureEvidence


def verified_ground(bootstrap, fixture, match):
    clubs = {row["id"]: str(row["code"]) for row in bootstrap["teams"]}
    kickoff = datetime.fromisoformat(fixture["kickoff_time"])
    structured = datetime.fromisoformat(match["kickoff"]).replace(
        tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
    if (
        int(match["matchId"]) != fixture["code"] or kickoff != structured
        or str(match["homeTeam"]["id"]) != clubs[fixture["team_h"]]
        or str(match["awayTeam"]["id"]) != clubs[fixture["team_a"]]
        or not match.get("ground")
    ):
        raise ValueError("Ground assignment does not agree with the archived fixture")
    return match["ground"]


def capture(artifact, fixture_id, coordinates, output):
    record, _, snapshot = archived_snapshot(artifact)
    with ZipFile(artifact / "captures.zip") as archive:
        bootstrap = json.loads(archive.read("raw_bootstrap.json"))
        fixtures = json.loads(archive.read("raw_fixtures.json"))
    fixture, = [row for row in fixtures if row["id"] == fixture_id and row["event"] == record["week"]]
    url = LEAGUE + f'v2/matches/{fixture["code"]}'
    raw, receipt = fetch_json(build_opener(NoRedirect()), url, snapshot.deadline)
    name = verified_ground(bootstrap, fixture, json.loads(raw))
    registry = json.loads(coordinates.read_bytes())
    venue = registry["venues"][name]
    coordinate_source, = [row for row in registry["sources"] if row["sha256"] == venue["source_sha256"]]
    received = datetime.fromisoformat(receipt["received_at"])
    coordinate_at = datetime.fromisoformat(coordinate_source["received_at"])
    if coordinate_at > received:
        raise ValueError("Ground normalization cannot precede its coordinate source")
    value = venue["coordinate"]
    payload = json_bytes({"season": snapshot.season, "venues": [{
        "fixture_id": fixture_id, "venue_id": venue["entity"], "latitude": value["latitude"],
        "longitude": value["longitude"], "effective_from": received.isoformat(),
    }]})
    evidence = CaptureEvidence(url, receipt["sha256"] + "/" + coordinate_source["sha256"],
                              sha256(payload).hexdigest(), received, received,
                              "Official fixture assignment and retained coordinate source")
    result = weather_capture(artifact, fixture_id, snapshot.deadline, value["latitude"],
                             value["longitude"], url, output, venue_receipt=(payload, evidence))
    (output / "ground.json").write_bytes(raw)
    (output / "venue.json").write_bytes(payload)
    (output / "ground-evidence.json").write_bytes(json_bytes({
        "fixture_receipt": receipt, "coordinate_receipt": coordinate_source,
        "venue_sha256": evidence.digest, "forecast_deadline": snapshot.deadline.isoformat(),
    }))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("fixture", type=int)
    parser.add_argument("coordinates", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.archive, args.fixture, args.coordinates, args.output), indent=2))
