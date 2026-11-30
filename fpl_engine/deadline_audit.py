"""Measure legacy candidate leakage and document gaps in as-of provenance."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

ROOT = "FPL-Core-Insights-main/data/"
SEASONS = {"2025-2026": 38, "2026-2027": 12}
SNAPSHOT_COLUMNS = {"snapshot_time", "captured_at", "published_at", "available_at"}


def audit(path: Path) -> dict:
    rounds = []
    with ZipFile(path) as archive:
        for season, last in SEASONS.items():
            def read(member: str) -> pd.DataFrame:
                return pd.read_csv(archive.open(f"{ROOT}{season}/{member}"))

            summaries = read("gameweek_summaries.csv").set_index("id", verify_integrity=True)
            previous = None
            for week in range(1, last + 1):
                prefix = f"By Gameweek/GW{week}/"
                stats = read(prefix + "player_gameweek_stats.csv")
                players = read(prefix + "players.csv")
                fixtures = read(prefix + "fixtures.csv")
                league = fixtures[fixtures.match_id.str.contains("-prem-", regex=False, na=False)]
                kickoff = pd.to_datetime(league.kickoff_time, utc=True, errors="coerce", format="mixed")
                summary = summaries.loc[week]
                deadline = pd.Timestamp(summary.deadline_time)
                current = set(stats.id) & set(players.player_id)
                rounds.append({
                    "season": season,
                    "week": week,
                    "deadline": deadline.isoformat(),
                    "gameweek_summary_snapshot_time": str(summary.snapshot_time),
                    "candidate_rows": len(current),
                    "target_week_new_candidates": len(current - previous) if previous is not None else None,
                    "previous_candidates_excluded_by_target_week": len(previous - current) if previous is not None else None,
                    "duplicate_stats_ids": int(stats.id.duplicated().sum()),
                    "duplicate_player_ids": int(players.player_id.duplicated().sum()),
                    "league_matches": int(league.match_id.nunique()),
                    "duplicate_league_match_ids": int(league.match_id.duplicated().sum()),
                    "missing_league_kickoffs": int(kickoff.isna().sum()),
                    "league_kickoffs_before_deadline": int((kickoff < deadline).sum()),
                    "capture_columns": {
                        "player_stats": sorted(SNAPSHOT_COLUMNS.intersection(stats)),
                        "player_identity": sorted(SNAPSHOT_COLUMNS.intersection(players)),
                        "fixture_schedule": sorted(SNAPSHOT_COLUMNS.intersection(fixtures)),
                    },
                })
                previous = current
    return {
        "rounds": rounds,
        "historical_forecast_eligible": False,
        "reason": (
            "The bundle does not establish predeadline versions of player identity, prices, "
            "availability or fixture allocations. The event summary snapshot date applies "
            "to the summary. Realized kickoff order cannot prove fixture publication time."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive), indent=2))


if __name__ == "__main__":
    main()
