"""Summarize settled decision and value ledgers without pooling grid cells."""
import argparse
import json
from pathlib import Path

from fpl_engine.additional_seasons import archive_rows
from research.tools.ownership_value import valued_decisions


def appeared(appearances, week, row, role):
    player = row[role]
    return player not in row["confirmed_blank_players"] and appearances[week, player]


def summarize(cell, value_weeks, appearances):
    decisions = [w for w in cell["weeks"] if "status" not in w["decision"]]
    stop = next((w for w in cell["weeks"] if "status" in w["decision"]), None)
    policies = {}
    for name, net in cell["net"].items():
        rows = [week["decision"][name] for week in decisions]
        if not rows:
            continue
        close = rows[-1]
        hits = sum(row["hits"] for row in rows)
        policies[name] = {
            "net": net, "gross": net + hits, "hits": hits,
            "captain_extras": sum(row["captain_bonus"] for row in rows),
            "autosub_points": sum(row["autosub_delta"] for row in rows),
            "retained_acquisition_points": sum(row["base_points_by_ownership"]["past_acquisition"] for row in rows),
            "vice_fallbacks": sum(
                not appeared(appearances, week["week"], row, "captain")
                and appeared(appearances, week["week"], row, "vice")
                for week, row in zip(decisions, rows)
            ),
            "bench_changes": [len(set(old["bench"]) ^ set(new["bench"])) // 2
                              for old, new in zip(rows, rows[1:])],
            "free_transfers": close["free_out"],
            **value_weeks[-1]["values"][name],
        }
    delta = policies["midfield_opponent"]["net"] - policies["recent_five"]["net"] if policies else None
    return {"ownership_options": cell["ownership_options"], "settled_rounds": len(decisions),
            "stop": stop, "midfielder_minus_recent_five": delta, "policies": policies}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "fixtures", "teams"):
        parser.add_argument(name, type=Path)
    parser.add_argument("results", nargs="+", type=Path)
    args = parser.parse_args()
    cells = []
    for path in args.results:
        cells.extend(json.loads(line) for line in path.read_text().splitlines() if line)
    appearances = archive_rows(args.archive).set_index(["week", "id"]).appeared.to_dict()
    report = [summarize(cell, valued_decisions(args.archive, cell, args.fixtures, args.teams)["weeks"], appearances)
              for cell in cells]
    print(json.dumps(report, indent=2))
