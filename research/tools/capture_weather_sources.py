"""Collect prospective weather context without generating an FPL forecast."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from urllib.request import build_opener
from zipfile import ZIP_DEFLATED, ZipFile

from fpl_engine.forecast import before_deadline
from fpl_engine.live import NoRedirect
from fpl_engine.official import read_public
from fpl_engine.providers import LEAGUE, METEO, fetch_json, weather_row
from research.tools.capture_fixture_weather import verified_ground


def capture(week, coordinates, output, limit):
    client = build_opener(NoRedirect())
    stores = {}

    def official(name, route):
        raw, receipt = read_public(client, route)
        stores[name] = raw, {"source": receipt.source, "sha256": receipt.digest,
                             "received_at": receipt.available_at.isoformat()}
        return json.loads(raw)

    bootstrap = official("bootstrap", "bootstrap-static/")
    event, = [row for row in bootstrap["events"] if row["id"] == week]
    deadline = datetime.fromisoformat(event["deadline_time"])
    if not before_deadline(datetime.now(timezone.utc), deadline):
        raise ValueError("This weather context must be collected before the official deadline")
    fixtures = official("fixtures", "fixtures/")
    calendar = [row for row in fixtures if row["event"] == week and row["kickoff_time"]
                and not row["started"]]
    registry = json.loads(coordinates.read_bytes())
    rows = []
    for fixture in sorted(calendar, key=lambda row: row["id"])[:limit]:
        identifier = fixture["id"]
        ground_name = f"fixture-{identifier}-ground"
        raw, receipt = fetch_json(client, LEAGUE + f'v2/matches/{fixture["code"]}', deadline)
        stores[ground_name] = raw, receipt
        ground = verified_ground(bootstrap, fixture, json.loads(raw))
        venue = registry["venues"][ground]
        coordinate_receipt, = [r for r in registry["sources"] if r["sha256"] == venue["source_sha256"]]
        if not before_deadline(datetime.fromisoformat(coordinate_receipt["received_at"]), deadline):
            raise ValueError("Coordinates were unavailable by the deadline")
        kickoff = datetime.fromisoformat(fixture["kickoff_time"])
        date = kickoff.date().isoformat()
        url = METEO + "?" + urlencode({"latitude": venue["coordinate"]["latitude"],
                                       "longitude": venue["coordinate"]["longitude"],
                                       "start_date": date, "end_date": date,
                                       "hourly": "temperature_2m,wind_speed_10m", "timezone": "UTC"})
        raw, receipt = fetch_json(client, url, deadline)
        stores[f"fixture-{identifier}-weather"] = raw, receipt
        rows.append({"ground": ground, "coordinate_receipt": coordinate_receipt,
                     **weather_row(json.loads(raw), identifier, kickoff, receipt["received_at"])})
        sleep(1)
    if not rows or not before_deadline(datetime.now(timezone.utc), deadline):
        raise ValueError("No valid predeadline weather observations")
    evidence = {"classification": "Prospective context only", "week": week,
                "deadline": deadline.isoformat(), "weather": rows,
                "coordinates_sha256": sha256(coordinates.read_bytes()).hexdigest(),
                "receipts": {name: receipt for name, (_, receipt) in stores.items()}}
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as archive:
        for name, (raw, _) in stores.items():
            archive.writestr(f"{name}.json", raw)
        archive.writestr("evidence.json", json.dumps(evidence, indent=2))
    with output.open("xb") as stream:
        stream.write(buf.getvalue())
    return {"sha256": sha256(buf.getvalue()).hexdigest(), "fixtures": len(rows), "deadline": deadline.isoformat()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("week", type=int)
    parser.add_argument("coordinates", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=1, choices=range(1, 11))
    args = parser.parse_args()
    print(json.dumps(capture(args.week, args.coordinates, args.output, args.limit), indent=2))
