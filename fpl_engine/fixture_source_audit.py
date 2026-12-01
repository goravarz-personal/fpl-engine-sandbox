"""Cross-check completed league fixtures without making publication-time claims."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo


def club_slug(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower().removesuffix(" fc")).strip("-")
    return "sunderland" if slug == "sunderland-afc" else slug


def audit(migration, external):
    """Match using the unique home/away pair and compare dates and scores."""
    archive = {}
    for path in sorted(migration.glob("GW*/fixtures.csv")):
        with path.open(newline="") as handle:
            for row in csv.DictReader(handle):
                _, separator, pairing = row["match_id"].partition("-prem-")
                if not separator:
                    continue
                if pairing in archive:
                    raise ValueError(f"Duplicate archive fixture {pairing}")
                archive[pairing] = row
    seen = set()
    unmatched = []
    discrepancies = []
    raw = external.read_bytes()
    for row in json.loads(raw)["matches"]:
        key = f'{club_slug(row["team1"])}-vs-{club_slug(row["team2"])}'
        if key in seen:
            raise ValueError(f"Duplicate independent fixture {key}")
        seen.add(key)
        original = archive.get(key)
        if original is None:
            unmatched.append(key)
            continue
        scheduled = datetime.fromisoformat(original["kickoff_time"])
        if scheduled.utcoffset() is None:
            raise ValueError(f"Archive fixture kickoff is missing a timezone: {key}")
        kickoff = scheduled.astimezone(ZoneInfo("Europe/London")).strftime("%Y-%m-%d %H:%M")
        score = [int(float(original[field])) for field in ("home_score", "away_score")]
        external_kickoff = f'{row["date"]} {row.get("time", "")}'
        external_score = row.get("score")
        if isinstance(external_score, dict):
            external_score = external_score.get("ft")
        if kickoff != external_kickoff or score != external_score:
            discrepancies.append({"fixture": key, "archive_kickoff": kickoff, "external_kickoff": external_kickoff,
                                  "archive_score": score, "external_score": external_score})

    return {
        "external_sha256": sha256(raw).hexdigest(), "archive_fixtures": len(archive),
        "external_fixtures": len(seen), "paired_fixtures": len(archive.keys() & seen),
        "archive_only": sorted(archive.keys() - seen), "external_only": sorted(unmatched),
        "discrepancies": discrepancies,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("migration", type=Path)
    parser.add_argument("external", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.migration, args.external), indent=2))


if __name__ == "__main__":
    main()
