"""Retain historical official league fixtures and team sheets at actual receipt time."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.request import build_opener
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fpl_engine.forecast import before_deadline
from fpl_engine.live import NoRedirect
from fpl_engine.official import _validate_research_event, check_finalized_event, read_public
from fpl_engine.providers import _structured_receipts


def capture(first, last, destination):
    if not 1 <= first <= last <= 38:
        raise ValueError("Use a bounded range of official completed rounds")
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=5)
    client = build_opener(NoRedirect())
    base = {name: read_public(client, endpoint) for name, endpoint in
            (("bootstrap", "bootstrap-static/"), ("fixtures", "fixtures/"))}
    bootstrap = json.loads(base["bootstrap"][0])
    calendar = json.loads(base["fixtures"][0])
    rounds = {row["id"]: row for row in bootstrap["events"]}
    year = datetime.fromisoformat(rounds[1]["deadline_time"]).year
    season = f"{year}-{(year + 1) % 100:02d}"
    jobs = []
    for week in range(first, last + 1):
        row = rounds[week]
        check_finalized_event({"season": season, "week": week, "deadline": row["deadline_time"]},
                              base["bootstrap"][0])
        event, evidence = read_public(client, f"event/{week}/live/")
        matches = [r for r in calendar if r["event"] == week]
        old = json.loads(event)
        _validate_research_event([{"fixture_id": r["id"], "week": week, "finished": r["finished"],
                                   "kickoff_at": r["kickoff_time"]} for r in matches],
                                 week, old, evidence.available_at)
        base[f"event_{week}"] = event, evidence
        jobs.extend((match, old, evidence.digest) for match in matches)
    if not before_deadline(max(e.available_at for _, e in base.values()), cutoff):
        raise ValueError("Historical receipt collection exceeded the read window")
    destination.mkdir()
    official = destination / "official-inputs.zip"
    with ZipFile(official, "x", compression=ZIP_DEFLATED) as package:
        for name, (raw, _) in sorted(base.items()):
            package.writestr(ZipInfo(f"{name}.json"), raw, compress_type=ZIP_DEFLATED)
        evidence = {name: asdict(e) for name, (_, e) in base.items()}
        package.writestr(ZipInfo("receipts.json"), json.dumps(evidence, default=datetime.isoformat, sort_keys=True),
                         compress_type=ZIP_DEFLATED)

    def collect(job):
        match, event, digest = job
        fixture = match["id"]
        try:
            record = _structured_receipts(season, match, bootstrap, event, cutoff, destination / str(fixture),
                                          {"checked_event_sha256": digest,
                                           "checked_fixtures_sha256": base["fixtures"][1].digest})
        except (ValueError, OSError) as exc:
            return {"fixture": fixture, "error": str(exc)}
        return {"fixture": fixture, "available_at": record["available_at"]}

    with ThreadPoolExecutor(max_workers=2) as executor:
        report = list(executor.map(collect, jobs))
    with ZipFile(destination / "captures.zip", "x", compression=ZIP_DEFLATED) as package:
        for path in sorted(destination.glob("*/*.json")):
            package.writestr(ZipInfo(path.relative_to(destination).as_posix()), path.read_bytes(),
                             compress_type=ZIP_DEFLATED)
    return {"season": season, "rounds": [first, last], "matches": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=int)
    parser.add_argument("last", type=int)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.first, args.last, args.destination), sort_keys=True, indent=2))
