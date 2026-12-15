"""Explain ranking and realized decision losses after checked settlement."""

from collections import defaultdict
from statistics import mean

from research.tools.dream_team_benchmark import budget_squad, hindsight, lineup_ceiling, unrestricted


def ranked(predictions, ids):
    return {pid: index for index, pid in enumerate(
        sorted(ids, key=lambda pid: (-predictions[pid], pid)), 1
    )}


def points_change(added, removed, values):
    if any(values.get(p) is None for p in (*added, *removed)):
        return None
    return sum(values[p] for p in added) - sum(values[p] for p in removed)


def analyze(snapshot, vectors, plans, labels):
    """Use common available players for ranking and legal archived plans for decisions."""
    outcomes = labels.players
    players = {p.player_id: p for p in snapshot.players}
    predictions = {name: {r.player.player_id: r.weekly_points[0] for r in rows}
                   for name, rows in vectors.items()}
    common = {p for p in outcomes if players[p].buyable
              and all(v.get(p) is not None for v in predictions.values())}
    actual = {pid: y.points for pid, y in outcomes.items()}
    by_role = defaultdict(set)
    for pid in common:
        by_role[players[pid].position].add(pid)
    truth_rank = {p: r for ids in by_role.values() for p, r in ranked(actual, ids).items()}
    ceilings = {name: hindsight(vectors["recent_five"], outcomes, select)
                for name, select in (("dream_xi", unrestricted), ("dream_squad", budget_squad))}
    reference = plans["recent_five"]["carried"]
    diagnostics = {}
    for name, forecasts in predictions.items():
        arm = plans[name]
        moved = arm["carried"]
        selected = {p: r for ids in by_role.values() for p, r in ranked(forecasts, ids).items()}
        incoming, outgoing = moved["incoming"], moved["outgoing"]
        shortlist = set(moved["xi"])
        recent_shortlist = set(reference["xi"])
        high = {p for p in common if actual[p] >= 7}
        values = []
        for direction, transfers in (("incoming", incoming), ("outgoing", outgoing)):
            for pid in sorted(transfers):
                values.append({"player": pid, "direction": direction, "position": players[pid].position,
                               "expected": forecasts.get(pid), "observed": actual.get(pid),
                               "forecast_position_rank": selected.get(pid),
                               "actual_position_rank": truth_rank.get(pid)})
        same_scope = moved["before"] == reference["before"]
        extras = set(incoming) - set(reference["incoming"])
        missed = set(reference["incoming"]) - set(incoming)
        retained = set(reference["outgoing"]) - set(outgoing)
        additionally_sold = set(outgoing) - set(reference["outgoing"])
        settled = arm["carried_settled"]
        owned_scope = None
        if "points" in settled:
            owned_scope = lineup_ceiling(moved | {"hits": moved["hit_points"]}, outcomes) - settled["points"]
        top = {p for p, _ in list(ranked(forecasts, common).items())[:20]}
        errors = {stratum: mean(abs(forecasts[p] - actual[p]) for p in ids) if ids else None
                  for stratum, ids in (("market", common), ("actual_7_plus", high),
                                       ("champion_xi", recent_shortlist & common),
                                       ("own_xi", shortlist & common))}
        diagnostics[name] = {
            "mae_by_cohort": errors, "high_returns_in_top20": len(top & high),
            "missed_high_returns": sorted(high - top),
            "transfers": values,
            "acquired_minus_sold_expected": points_change(incoming, outgoing, forecasts),
            "acquired_minus_sold_checked": points_change(incoming, outgoing, actual),
            "same_state_alternative_signings_checked_delta": points_change(extras, missed, actual) if same_scope else None,
            "same_state_differing_transfer_players_checked_delta": (
                points_change(extras | retained, missed | additionally_sold, actual) if same_scope else None
            ),
            "fixed_post_transfer_squad_lineup_regret": owned_scope,
            **{f"{key}_exact_cohort_regret": ceiling["realized_points"] - arm[f"{key}_settled"]["points"]
               if ceiling.get("status") == "certified_cohort_optimum" and "points" in arm[f"{key}_settled"] else None
               for key, ceiling in ceilings.items()},
        }
    return {"common_rank_players": len(common), "position_rank_population": {role: len(ids) for role, ids in by_role.items()},
            "hindsight": {name: {k: o[k] for k in ("status", "realized_points", "optimality_upper_bound") if k in o}
                          for name, o in ceilings.items()}, "policies": diagnostics}
