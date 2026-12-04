"""Outfield event components from a retained official source origin."""
from collections import defaultdict
import json

from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.position_event_forecasts import run_origin


FIELDS = ("expected_minutes", "goal_points", "assist_points_proxy",
          "clean_sheet_points", "defensive_contribution_points")


def capped_weekly(fixtures, first_week):
    """Aggregate known fixtures within the capped club window."""
    if not fixtures:
        return {}
    by_week = defaultdict(list)
    for fixture in fixtures:
        by_week[fixture["week"]].append(fixture)
    return {
        week: {
            "included_fixtures": len(by_week[week]),
            **{key: sum(row[key] for row in by_week[week])
               if all(row.get(key) is not None for row in by_week[week]) else None
               for key in FIELDS},
        }
        for week in range(first_week, max(by_week) + 1)
    }


def run():
    report = run_origin(GW14, SHA14, outfield_preview=True)
    players = {pid: row["outfield_fixtures"] for pid, row in report["vectors"].items()
               if "outfield_fixtures" in row}
    rows = [f for fixtures in players.values() for f in fixtures if "goal_points" in f]
    return {"classification": "Fixture components only; uncalibrated archived-origin projections",
            "sources": report["sources"], "supported_players": len(players),
            "complete_fixture_rows": len(rows), "component_coverage": {
                field: sum(row[field] is not None for row in rows) for field in FIELDS},
            "players": {pid: {"fixtures": fixtures, "capped_gameweeks": capped_weekly(fixtures, report["week"])}
                        for pid, fixtures in players.items()}}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
