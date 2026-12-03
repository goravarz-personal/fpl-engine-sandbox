"""Optional fixture-specific keeper projections on a retained source origin."""
from itertools import combinations
import json

from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.position_event_forecasts import run_origin


def run():
    report = run_origin(GW14, SHA14, keeper_preview=True)
    keepers = {pid: row["next_fixtures"] for pid, row in report["vectors"].items()
               if "next_fixtures" in row}
    complete = [rows for rows in keepers.values() if len(rows) == 5 and
                all("component_points" in row for row in rows)]
    common_calendar = [(pid, rows) for pid, rows in keepers.items()
                       if len(rows) == 5 and all("component_points" in row for row in rows)
                       and len({row["week"] for row in rows}) == 5]
    switches, eligible = 0, 0
    for (_, a), (_, b) in combinations(common_calendar, 2):
        if [r["week"] for r in a] != [r["week"] for r in b]:
            continue
        eligible += 1
        edge = [x["points_with_unchanged_residual"] - y["points_with_unchanged_residual"]
                for x, y in zip(a, b)]
        switches += min(edge) < 0 < max(edge)
    return {"classification": "Archived projection sensitivity, no checked target evaluation",
            "source": report["sources"], "keepers": keepers,
            "fully_supported_five_fixtures": len(complete),
            "same_calendar_keeper_pairs": eligible, "pairs_where_projected_leader_switches": switches,
            "keepers_with_variable_projection": sum(
                len({row["component_points"] for row in rows}) > 1 for rows in complete)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
