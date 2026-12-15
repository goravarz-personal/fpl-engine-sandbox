"""Attribute checked GW14 differences for the repository's hypothetical squad."""

import json
from pathlib import Path

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from fpl_engine.scoring import settle
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.scoring_distribution import checked_receipts


def score_breakdown(row, outcomes):
    """Reconcile starting points, bench substitutions and armband scoring."""
    xi, bench = tuple(row["xi"]), tuple(row["bench"])
    score = settle(xi, bench, row["captain"], row["vice"], outcomes, hit_points=row["hits"])
    return {
        "starting_xi": sum(outcomes[p].points for p in xi),
        "autosub": sum(outcomes[i].points - outcomes[o].points for o, i in score.substitutions),
        "captain": score.captain_bonus,
        "hits": -row["hits"],
        "net": score.points,
        "scoring_captain": score.bonus_player,
        "substitutions": score.substitutions,
    }


def run():
    snapshot, inputs = read_input_archive(GW14, SHA14)
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    rules = json.loads(Path("configs/official-2026-27.json").read_bytes())
    plan = advise(snapshot, inputs, settings, rules)
    outcomes = checked_fixture_outcomes(snapshot, checked_receipts(), audit_same_round_kickoff_revision=True)
    labels = ("hold", "immediate_free", "rolling_free")
    projections = {row["id"]: row for row in plan["player_forecasts"]}

    def evidence(pid):
        forecast = projections[pid]
        return {"player_id": pid, "name_as_captured": forecast["name"],
                "projected_points": forecast["points"], "status": forecast["status"],
                "excluded_from_current_xi": forecast["excluded_from_current_xi"],
                "prior_checked_usage_weeks": forecast.get("checked_usage_weeks"),
                "prior_start_fraction": forecast.get("observed_start_fraction"),
                "prior_mean_minutes": forecast.get("observed_minutes_per_week"),
                "checked_minutes": outcomes.minutes[pid], "checked_points": outcomes.players[pid].points,
                "checked_appeared": outcomes.players[pid].appeared}

    policies = {}
    for label in labels:
        row = plan["alternatives"][label]
        actual = score_breakdown(row, outcomes.players)
        xi = sum(projections[p]["points"] for p in row["xi"])
        projected = {"starting_xi": xi, "captain": projections[row["captain"]]["points"],
                     "hits": -row["hits"], "net": row["expected_net"]}
        policies[label] = {
            "projected": projected, "actual": actual,
            "nominal_vice": row["vice"], "vice": evidence(row["vice"]),
            "captain": evidence(row["captain"]),
            "incoming": [evidence(p["id"]) for p in row["incoming"]],
            "outgoing": [evidence(p["id"]) for p in row["outgoing"]],
        }
    comparisons = {}
    hold = policies["hold"]
    for label in labels[1:]:
        row = policies[label]
        comparisons[label] = {key: row["actual"][key] - hold["actual"][key]
                              for key in ("starting_xi", "autosub", "captain", "hits", "net")}
        comparisons[label]["projected_net_delta"] = row["projected"]["net"] - hold["projected"]["net"]
    return {"classification": "Archived retrospective attribution, public hypothetical squad",
            "source_sha256": SHA14,
            "settlement_sha256": {key: evidence.digest for key, (_, evidence) in checked_receipts().items()},
            "policies": policies, "differences_from_hold": comparisons,
            "unavailable_attribution": "Original frozen hypothetical drafts lack player forecasts and differ in resources."}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
