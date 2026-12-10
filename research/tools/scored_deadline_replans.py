"""Settle different rolling horizons after a common archived first decision."""

import json
from pathlib import Path

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.compare_deadline_replans import compare
from research.tools.dream_team_benchmark import realized
from research.tools.joint_score_distribution import read_checked


def compare_settled(hold, policies, labels):
    results = {name: realized(plan, labels) if plan["status"] == "feasible"
               else {"status": "infeasible"} for name, plan in {"hold": hold, **policies}.items()}
    baseline = results["hold"]
    return {name: score | {
        "net_delta_vs_hold": score["points"] - baseline["points"]
        if score["status"] == baseline["status"] == "scored" else None,
    } for name, score in results.items()}


def run():
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    first = read_input_archive(GW13, SHA13)
    second = read_input_archive(GW14, SHA14)
    diagnostics = compare(first, second, settings | {"current_gameweek": 13}, profile)
    origin, captures = second
    state = diagnostics["common_second_state"]
    shorter = advise(origin, captures, state, profile, club_games=3)["alternatives"]
    longer = diagnostics["fresh_rolling_policy"]
    plans = {"immediate_free": shorter["immediate_free"],
             "three_club_matches": shorter["rolling_free"], "five_club_matches": longer}
    checked = read_checked(ROOT / "gw14-checked-receipts.zip")
    labels = checked_fixture_outcomes(origin, checked, audit_same_round_kickoff_revision=True)
    hold = diagnostics["fixed_second_ownership"]
    return {"classification": "One observed archived replan on a shared hypothetical state",
            "initial_market_sha256": SHA13, "settled_market_sha256": SHA14,
            "checked_results_sha256": checked["event"][1].digest,
            "scope": "First decision common; checked settlement covers only the second deadline",
            "common_second_state": state, "plans": {"hold": hold, **plans},
            "settled": compare_settled(hold, plans, labels.players)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
