"""Bound observed manager spells from retained official context receipts."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path

from fpl_engine.context_preview import read_reports


def observed_spells(reports):
    by_club = defaultdict(dict)
    for row in reports:
        previous = by_club[row.club].get(row.fixture_id)
        if previous is None or row.published_at > previous.published_at:
            by_club[row.club][row.fixture_id] = row
    records = []
    for club, matches in sorted(by_club.items()):
        spells = []
        for match in sorted(matches.values(), key=lambda row: row.kickoff):
            if not spells or spells[-1]["manager"] != match.manager:
                spells.append({"manager": match.manager, "first_observed_match": match.kickoff.isoformat(),
                               "formations": [], "fixtures": []})
            current = spells[-1]
            current["last_observed_match"] = match.kickoff.isoformat()
            current["formations"].append(match.formation)
            current["fixtures"].append(match.fixture_id)
        records.append({"club": club, "observed_spells": spells})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--season", default="2026-27")
    parser.add_argument("--as-of", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    evidence, reports = [], []
    for source in args.sources:
        rows, digest = read_reports(source, args.season, args.as_of)
        evidence.append(digest)
        reports.extend(rows)
    print(json.dumps({"classification": "Observed manager spells; appointment and departure dates unknown",
                      "as_of": args.as_of.isoformat(), "archives": evidence,
                      "clubs": observed_spells(reports)}, indent=2))


if __name__ == "__main__":
    main()
