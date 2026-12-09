"""Offline next-round Dream XI, budget squad, and checked hindsight comparison."""

import argparse
from collections import Counter
from dataclasses import asdict, replace
import json
from itertools import combinations, permutations, product
import os
from statistics import mean
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise, operational_forecasts, rules_from
from fpl_engine.scoring import settle
from fpl_engine.transfers import NoLegalPlan, SQUAD_COUNTS, SquadState, optimize
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.form_decisions import FORMATIONS
from research.tools.high_return_metrics import rank_metrics
from research.tools.joint_score_distribution import forecasts, read_checked
from research.tools.joint_score_ownership import challenger_vectors

BUDGET_TENTHS = 1000
PROFILE = Path("configs/official-2026-27.json")
METHODS = ("recent_five", "minutes_hurdle")


def expected(vectors):
    return {row.player.player_id: row.weekly_points[0] for row in vectors}


def unrestricted(vectors):
    """Maximize XI plus armband within formation, regardless of price and club."""
    points = expected(vectors)
    roles = {role: sorted(
        (r.player.player_id for r in vectors if r.player.buyable and r.player.position == role
         and points[r.player.player_id] is not None),
        key=lambda pid: (-points[pid], pid),
    ) for role in SQUAD_COUNTS}
    options = [tuple(p for (role, n) in zip(SQUAD_COUNTS, shape, strict=True) for p in roles[role][:n])
               for shape in FORMATIONS if all(len(roles[role]) >= n
                                              for role, n in zip(SQUAD_COUNTS, shape, strict=True))]
    if not options:
        raise NoLegalPlan("No formation with complete forecast coverage")
    xi = max(options, key=lambda team: (sum(points[p] for p in team) + max(points[p] for p in team),
                                       tuple(-p for p in team)))
    captain, vice = sorted(xi, key=lambda p: (-points[p], p))[:2]
    return {"xi": xi, "bench": [], "captain": captain, "vice": vice,
            "projected_points": sum(points[p] for p in xi) + points[captain]}


def budget_squad(vectors, origin=None, budget=BUDGET_TENTHS):
    """Use the same price, position, club and captain constraints for every arm."""
    move = optimize(vectors, SquadState((), budget, 15), 1, free_transfer_cap=15,
                    _draft=True, include_captain=True)
    xi, = move.weekly_lineups
    points, market = expected(vectors), {r.player.player_id: r.player for r in vectors}
    if origin is None:
        captain, vice = sorted(xi, key=lambda p: (-points[p], p))[:2]
    else:
        captain, vice = select_captains(xi, vectors, origin)
    bench = sorted(dict(move.state.purchase_prices).keys() - set(xi), key=lambda p: (
        market[p].position != "GK", points[p] is None, -(points[p] or 0), p))
    return {"xi": xi, "captain": captain, "vice": vice, "bench": bench,
            "spent_tenths": budget - move.state.bank_tenths,
            "projected_points": sum(points[p] for p in xi) + points[captain]}


def realized(plan, outcomes):
    xi, bench = tuple(plan["xi"]), tuple(plan["bench"])
    lacking = set(xi + bench) - outcomes.keys()
    if lacking:
        return {"status": "missing_checked_players", "players": sorted(lacking)}
    captain, vice = plan["captain"], plan["vice"]
    if bench:
        chip = plan.get("chip")
        score = asdict(settle(xi, bench, captain, vice, outcomes,
                              hit_points=plan.get("hits", 0), bench_boost=chip == "bench_boost",
                              triple_captain=chip == "triple_captain"))
    else:
        effective = next((p for p in (captain, vice) if outcomes[p].appeared), None)
        bonus = outcomes[effective].points if effective is not None else 0
        score = {"points": sum(outcomes[p].points for p in xi) + bonus,
                 "captain_bonus": bonus, "bonus_player": effective, "lineup": xi, "substitutions": []}
    best_captain = max(next((outcomes[p].points for p in pair if outcomes[p].appeared), 0)
                       for pair in permutations(xi, 2))
    return {"status": "scored", **score,
            "captain_regret_on_original_xi": best_captain - score["captain_bonus"]
            if plan.get("chip") != "triple_captain" else 2 * best_captain - score["captain_bonus"]}


def hindsight(vectors, outcomes, selector):
    """Check an achievable oracle against a legal optimistic upper bound.

    A nonnegative upper bound covers vacancies, substitutions and no captain
    credit. Only players with reconciled outcomes in the predeadline buyable
    universe can be included in either solve.
    """
    common = [r for r in vectors if r.player.buyable and r.player.player_id in outcomes]
    optimum = tuple(replace(r, weekly_points=(outcomes[r.player.player_id].points
                                             if r.weekly_points[0] is not None
                                             and outcomes[r.player.player_id].appeared else None,))
                    for r in common)
    ceiling = tuple(replace(r, weekly_points=(max(0, outcomes[r.player.player_id].points),))
                    for r in common)
    try:
        lineup = selector(optimum)
        optimistic = selector(ceiling)
    except NoLegalPlan:
        return {"status": "infeasible_checked_cohort", "candidates": len(common)}
    score = realized(lineup, outcomes)
    bound = optimistic["projected_points"]
    return {"status": "certified_cohort_optimum" if score["points"] == bound else "bounded_cohort_optimum",
            "candidates": len(common), "optimality_upper_bound": bound,
            "valid_lineup": lineup, "realized_points": score["points"]}


def lineup_ceiling(plan, outcomes):
    """Maximize points using only the original 15 and normal sub/captain rules."""
    points = {pid: outcomes[pid].points for pid in (*plan["xi"], *plan["bench"])}
    roles = {role: sorted((p for p in points if outcomes[p].position == role)) for role in SQUAD_COUNTS}
    chip = plan.get("chip")
    best = None
    for shape in FORMATIONS:
        for groups in product(*(combinations(roles[role], n) for role, n in zip(SQUAD_COUNTS, shape, strict=True))):
            xi = tuple(p for group in groups for p in group)
            bench = sorted(set(points) - set(xi), key=lambda p: (outcomes[p].position != "GK", p))
            # Armband bonus is independent of bench order and substitutions.
            captain, vice = max(permutations(xi, 2), key=lambda pair: (
                next((points[p] for p in pair if outcomes[p].appeared), 0), pair
            ))
            for order in permutations(bench[1:]):
                score = settle(xi, (bench[0], *order), captain, vice, outcomes,
                               hit_points=plan.get("hits", 0), bench_boost=chip == "bench_boost",
                               triple_captain=chip == "triple_captain")
                best = score.points if best is None else max(best, score.points)
    return best


def evaluate(vectors, selected, labels, official_dream_team):
    outcomes = labels.players
    report = {}
    for name, selector in (("unrestricted_xi", unrestricted), ("budget_squad", budget_squad)):
        ceiling = hindsight(vectors[METHODS[0]], outcomes, selector)
        plans = {}
        for method in METHODS:
            plan = selected[method][name]
            actual = realized(plan, outcomes)
            if actual["status"] == "scored" and ceiling.get("status") == "certified_cohort_optimum":
                points = ceiling["realized_points"]
                actual.update(regret_to_checked_cohort=points - actual["points"],
                              hindsight_points_captured=actual["points"] / points if points else None,
                              hindsight_xi_players_identified=len(
                                  set(ceiling["valid_lineup"]["xi"]) & set(plan["xi"])))
            if name == "budget_squad" and actual["status"] == "scored":
                same_squad = lineup_ceiling(plan, outcomes)
                bench = plan["bench"]
                best_order = max(settle(tuple(plan["xi"]), (bench[0], *order),
                                        plan["captain"], plan["vice"], outcomes).points
                                 for order in permutations(bench[1:]))
                actual.update(same_squad_hindsight_points=same_squad,
                              xi_bench_and_armband_regret=same_squad - actual["points"],
                              bench_order_regret=best_order - actual["points"],
                              xi_and_armband_regret_after_best_bench=same_squad - best_order)
            plans[method] = {"forecast": plan, "realized": actual,
                             "official_dream_team_xi_hits": len(set(plan["xi"]) & official_dream_team)}
        base, candidate = (plans[name]["realized"] for name in METHODS)
        report[name] = {"plans": plans, "checked_cohort_hindsight": ceiling,
                        "challenger_points_delta": candidate["points"] - base["points"]
                        if candidate["status"] == base["status"] == "scored" else None}
    forecasts_by_model = {name: expected(rows) for name, rows in vectors.items()}
    actual = {pid: row.points for pid, row in outcomes.items()}
    report["rank_metrics"] = rank_metrics(forecasts_by_model, actual,
                                          {p: r.position for p, r in outcomes.items()}, labels.minutes)
    eligible = {r.player.player_id for r in vectors[METHODS[0]] if r.player.buyable}
    ranked_cohort = sorted(eligible & outcomes.keys() &
                           {p for p in actual if all(v.get(p) is not None for v in forecasts_by_model.values())})
    for model, values in forecasts_by_model.items():
        top = sorted(ranked_cohort, key=lambda p: (-values[p], p))[:20]
        positions = {r.player.position for r in vectors[model]}
        report.setdefault("position_rmse", {})[model] = {
            role: mean((values[p] - actual[p]) ** 2 for p in cohort) ** .5
            for role in sorted(positions)
            if (cohort := [p for p in ranked_cohort if outcomes[p].position == role])
        }
        report.setdefault("overall_high_return", {})[model] = {
            "common_players": len(ranked_cohort), "selected": len(top),
            "thresholds": {n: {"hits": sum(actual[p] >= n for p in top),
                               "actual": sum(actual[p] >= n for p in ranked_cohort)} for n in (7, 10, 15)},
        }
    return report



def owned_decision_report(candidates, selected, outcomes):
    """Audit evaluated legal actions after selection, with no hindsight input to planning."""
    actions = {}
    for name, plan in candidates.items():
        actual = realized(plan, outcomes)
        if actual["status"] == "scored":
            ceiling = lineup_ceiling(plan, outcomes)
            actual.update(same_post_action_squad_hindsight_net=ceiling,
                          same_post_action_squad_regret=ceiling - actual["points"],
                          vice_fallback_used=actual["bonus_player"] == plan["vice"])
        actions[name] = actual
    selected_result = actions[selected]
    hold = actions.get("hold", {})
    common = all(actual["status"] == "scored" for actual in actions.values())
    best = max((actual["same_post_action_squad_hindsight_net"] for actual in actions.values()),
               default=None) if common else None
    return {
        "action": selected, "recommendation": candidates[selected], "realized": selected_result,
        "evaluated_actions": actions,
        "realized_net_delta_vs_hold": selected_result["points"] - hold["points"]
        if selected_result["status"] == hold.get("status") == "scored" else None,
        "best_checked_evaluated_action_hindsight_net": best,
        "regret_to_best_checked_evaluated_action": best - selected_result["points"] if best is not None else None,
        "hindsight_scope": "Exact lineup, armbands and bench within each evaluated post-action squad",
    }


def run(ownership=None):
    profile = json.loads(PROFILE.read_bytes())
    report = {}
    for week, source, digest in ((13, GW13, SHA13), (14, GW14, SHA14)):
        origin, receipts = read_input_archive(source, digest)
        bootstrap = json.loads(receipts["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        recent, *_ = operational_forecasts(origin, receipts, bootstrap, rules, 3)
        counts = Counter(club for f in origin.fixtures if f.week == origin.week for club in (f.home, f.away))
        hurdle = challenger_vectors(recent, forecasts(origin, receipts), counts)
        vectors = dict(zip(METHODS, (recent, hurdle), strict=True))
        # No outcome data enters any selection arm.
        plans = {name: {"unrestricted_xi": unrestricted(rows), "budget_squad": budget_squad(rows, origin)}
                 for name, rows in vectors.items()}
        actual_plan = None
        if ownership is not None and ownership.get("current_gameweek") == week:
            info = advise(origin, receipts, ownership, profile, allow_hit=True, compare_chips=True)
            candidates = {k: v for k, v in info["alternatives"].items() if v["status"] == "feasible"}
            candidates.update(info["chip_scenarios"])
            actual_plan = max(candidates, key=lambda name: (
                candidates[name]["expected_net"], candidates[name]["chip"] == "hold",
                -len(candidates[name]["incoming"]), name,
            ))
        checked = read_checked(ROOT / f"gw{week}-checked-receipts.zip")
        labels = checked_fixture_outcomes(origin, checked, audit_same_round_kickoff_revision=True)
        dream_ids = {row["id"] for row in json.loads(checked["event"][0])["elements"]
                     if row["stats"].get("in_dreamteam") is True}
        report[week] = {"source_sha256": digest, "checked_digests": {k: e.digest for k, (_, e) in checked.items()},
                        "matched_targets": len(labels.players), "official_dream_team_ids": sorted(dream_ids),
                        **evaluate(vectors, plans, labels, dream_ids),
                        "private_owned": {"status": "no_verified_owner_state"}}
        if actual_plan is not None:
            report[week]["private_owned"] = {
                "status": "private_immediate_comparison",
                **owned_decision_report(candidates, actual_plan, labels.players),
            }
    return {"classification": "Retrospective checked archives; no independent forecast seal",
            "budget_tenths": BUDGET_TENTHS, "same_round_kickoff_revision": True, "origins": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-ownership", type=Path, help="owner-confirmed input outside working tree")
    parser.add_argument("--private-output", type=Path, help="new output file outside working tree")
    args = parser.parse_args()
    if (args.private_ownership is None) != (args.private_output is None):
        parser.error("Private ownership and private output are required together")
    if args.private_ownership:
        repo = Path(__file__).resolve().parents[2]
        if any(path.resolve().is_relative_to(repo) for path in
               (args.private_ownership, args.private_output)):
            parser.error("Keep private input and output outside the repository")
        ownership = json.loads(args.private_ownership.read_bytes())
        if ownership.get("current_gameweek") not in (13, 14):
            parser.error("Private ownership must match one of the archived origins")
        report = json.dumps(run(ownership), sort_keys=True, separators=(",", ":")) + "\n"
        fd = os.open(args.private_output, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w") as target:
            target.write(report)
    else:
        print(json.dumps(run(), sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
