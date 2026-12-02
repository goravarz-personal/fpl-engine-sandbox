"""Compare fixture versions using two receipt-dated captures."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.forecast import before_deadline
from fpl_engine.settlement import archived_snapshot


def fixture_version(artifact):
    _, digest, snapshot = archived_snapshot(artifact)
    with ZipFile(artifact / "captures.zip") as archive:
        raw = archive.read("raw_fixtures.json")
        receipt = json.loads(archive.read("manifest.json"))["raw_fixtures"]
    if sha256(raw).hexdigest() != receipt["sha256"]:
        raise ValueError("Fixture receipt digest mismatch")
    return snapshot.season, digest, datetime.fromisoformat(receipt["received_at"]), json.loads(raw)


def changes(older, newer):
    season, old_digest, old_at, previous = older
    new_season, new_digest, new_at, latest = newer
    if season != new_season or not before_deadline(old_at, new_at):
        raise ValueError("Calendar versions must be chronological within one season")
    a = {row["id"]: (row["event"], row["kickoff_time"]) for row in previous}
    b = {row["id"]: (row["event"], row["kickoff_time"]) for row in latest}
    y = []
    for fixture_id in sorted(a.keys() | b.keys()):
        if a.get(fixture_id) != b.get(fixture_id):
            y.append({"fixture_id": fixture_id, "old": a.get(fixture_id), "new": b.get(fixture_id)})
    return {
        "season": season, "older_at": old_at.isoformat(), "newer_at": new_at.isoformat(),
        "older_digest": old_digest, "newer_digest": new_digest, "changes": y,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("older", type=Path)
    parser.add_argument("newer", type=Path)
    args = parser.parse_args()
    print(json.dumps(changes(fixture_version(args.older), fixture_version(args.newer)), indent=2))


if __name__ == "__main__":
    main()
