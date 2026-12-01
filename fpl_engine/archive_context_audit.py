"""Inventory migration football context without admitting it as as-of data."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

FIELDS = {
    "lineups.csv": ("formation", "lineup_status"),
    "match_enrichment.csv": ("travel_distance_km", "weather_description", "temperature_c",
                             "wind_speed", "pitch_condition"),
    "incidents.csv": ("secondary_player_id", "assist_player_id"),
}


def coverage(root):
    report = {}
    for season in sorted(path for path in root.iterdir() if (path / "By Gameweek").is_dir()):
        sources = {}
        for filename, fields in FIELDS.items():
            paths = sorted((season / "By Gameweek").glob(f"GW*/{filename}"))
            counts = Counter()
            kinds = Counter()
            match_ids = set()
            by_field = {field: set() for field in fields}
            for path in paths:
                with path.open(newline="", encoding="utf-8-sig") as handle:
                    for row in csv.DictReader(handle):
                        match = row.get("match_id", "")
                        if "-prem-" not in match:
                            continue
                        counts["rows"] += 1
                        match_ids.add(match)
                        for field in fields:
                            if row.get(field, "").strip():
                                counts[field] += 1
                                by_field[field].add(match)
                        if filename == "incidents.csv":
                            kinds[row["incident_type"]] += 1
            sources[filename] = {
                "file_count": len(paths), "league_rows": counts["rows"],
                "league_matches": len(match_ids),
                "nonempty": {field: {"rows": counts[field], "matches": len(by_field[field])}
                             for field in fields},
                **({"incident_types": dict(sorted(kinds.items()))} if filename == "incidents.csv" else {}),
            }
        report[season.name] = sources
    return {"classification": "coverage only; unverified historical availability", "seasons": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("migration", type=Path)
    args = parser.parse_args()
    print(json.dumps(coverage(args.migration), indent=2))


if __name__ == "__main__":
    main()
