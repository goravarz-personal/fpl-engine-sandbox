"""Measure historical formation interactions from predeadline match receipts."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path

from fpl_engine.context_preview import read_reports
from fpl_engine.football import published_reports


def interactions(reports, deadline):
    rows = published_reports(reports, deadline)
    by_match = {(row.fixture_id, row.club): row for row in rows}
    coverage = Counter()
    counts = defaultdict(Counter)
    for row in rows:
        if not row.manager or not row.opposing_manager:
            continue
        pair = row.manager, row.opposing_manager
        coverage[pair] += 1
        rival = by_match.get((row.fixture_id, row.opponent))
        if (
            rival is None or rival.opponent != row.club
            or rival.manager != row.opposing_manager or rival.opposing_manager != row.manager
            or rival.kickoff != row.kickoff or not row.formation or not rival.formation
        ):
            continue
        counts[pair][row.formation, rival.formation] += 1
    return [
        {"manager": pair[0], "opponent_manager": pair[1], "observed_reports": coverage[pair],
         "formation_pairs": [
             {"formation": formation, "opposition_formation": opposition, "matches": count}
             for (formation, opposition), count in sorted(counts[pair].items())
         ] or None}
        for pair in sorted(coverage)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    args = parser.parse_args()
    reports, digests = [], []
    for source in args.sources:
        rows, digest = read_reports(source, "2026-27", args.as_of)
        reports.extend(rows)
        digests.append(digest)
    print(json.dumps({
        "classification": "Receipt-bounded descriptive interactions; no causal estimate",
        "as_of": args.as_of.isoformat(), "archives": digests,
        "matchups": interactions(reports, args.as_of),
    }, indent=2))


if __name__ == "__main__":
    main()
