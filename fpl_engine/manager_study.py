"""Summarize observed manager and formation history from verified receipts."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
from statistics import median

from fpl_engine.context_preview import read_reports
from fpl_engine.forecast import before_deadline
from fpl_engine.settlement import archived_snapshot


def study(artifact, context_paths, as_of):
    _, digest, snapshot = archived_snapshot(artifact)
    if not before_deadline(as_of, snapshot.deadline):
        raise ValueError("Context audit cutoff must precede the target deadline")
    reports, sources = {}, []
    for path in context_paths:
        rows, sha = read_reports(path, snapshot.season, as_of)
        sources.append(sha)
        for row in rows:
            key = row.fixture_id, row.club
            if key not in reports or row.published_at > reports[key].published_at:
                reports[key] = row
    fixture_home = {fixture.fixture_id: fixture.home for fixture in snapshot.fixtures}
    clubs = defaultdict(list)
    for (fixture, club), row in reports.items():
        if fixture not in fixture_home:
            raise ValueError("Structured receipt fixture does not match the fixture archive")
        clubs[club].append(row)
    results = []
    for club, rows in sorted(clubs.items()):
        rows.sort(key=lambda row: row.kickoff)
        locations = defaultdict(list)
        for row in rows:
            locations["home" if fixture_home[row.fixture_id] == club else "away"].append(
                3 if row.goals > row.goals_against else int(row.goals == row.goals_against),
            )
        substitutions = [minute for row in rows for _, minute in row.substitute_minutes]
        results.append({
            "club": club, "matches": len(rows), "manager_ids": sorted({row.manager for row in rows}),
            "observed_manager_changes": sum(a.manager != b.manager for a, b in zip(rows, rows[1:])),
            "formation_counts": dict(Counter(row.formation for row in rows)),
            "last_observed_manager": rows[-1].manager, "last_observed_formation": rows[-1].formation,
            "home_points_and_games": [sum(locations["home"]), len(locations["home"])],
            "away_points_and_games": [sum(locations["away"]), len(locations["away"])],
            "observed_substitution_minute_median": median(substitutions) if substitutions else None,
        })
    matches = [row for (fixture, club), row in reports.items() if fixture_home[fixture] == club]
    pair_counts = Counter(tuple(sorted((row.manager, row.opposing_manager))) for row in matches)
    return {
        "classification": "Small receipt-dated historical summary for subsequent origins only",
        "as_of": as_of.isoformat(), "forecast_sha256": digest, "sources": sources,
        "matches": len(matches), "manager_ids": len({row.manager for row in reports.values()}),
        "manager_pair_repeats": sum(count > 1 for count in pair_counts.values()),
        "clubs": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("contexts", nargs="+", type=Path)
    parser.add_argument("--as-of", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    print(json.dumps(study(args.artifact, args.contexts, args.as_of), indent=2))


if __name__ == "__main__":
    main()
