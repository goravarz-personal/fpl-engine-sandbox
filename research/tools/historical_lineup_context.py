"""Summarize observed historical lineups without inventing appointments."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from statistics import mean


def summarize(records):
    previous = {}
    shapes, changes, turnover = Counter(), [], {"at_most_four_days": [], "over_four_days": []}
    for match in sorted(records, key=lambda row: (row["kickoff"], row["fixture"])):
        kickoff = datetime.fromisoformat(match["kickoff"])
        if match["http"] != 200 or set(match["teams"]) != {"home_team", "away_team"}:
            raise ValueError("Incomplete lineup coverage")
        for team in match["teams"].values():
            club = team["provider_team"]
            shape = "-".join(map(str, team["formation_lines"]))
            if len(team["manager_ids"]) != 1 or team["unmapped_starters"]:
                raise ValueError("Incomplete match-level manager or player identities")
            manager, = team["manager_ids"]
            lineup = set(team["fpl_starters"])
            shapes[(club, manager, shape)] += 1
            if club in previous:
                prior_manager, prior_kickoff, prior_fixture, prior_lineup = previous[club]
                if manager != prior_manager:
                    changes.append({"club": club, "previous_manager": prior_manager,
                                    "observed_manager": manager, "previous_fixture": prior_fixture,
                                    "observed_fixture": match["fixture"],
                                    "previous_kickoff": prior_kickoff.isoformat(),
                                    "observed_kickoff": kickoff.isoformat()})
                else:
                    short = (kickoff - prior_kickoff).total_seconds() <= 4 * 86400
                    turnover["at_most_four_days" if short else "over_four_days"].append(len(lineup - prior_lineup))
            previous[club] = manager, kickoff, match["fixture"], lineup
    return {"classification": "Descriptive observed match lineups, no appointment or selection model",
            "fixtures": len(records), "manager_transitions": changes,
            "formations": [{"provider_club": c, "manager": m, "shape": s, "matches": count}
                           for (c, m, s), count in sorted(shapes.items())],
            "same_manager_turnover": {g: {"pairs": len(v), "mean_changes": mean(v) if v else None}
                                      for g, v in turnover.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lineups", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(json.loads(args.lineups.read_bytes())["records"]), indent=2))
