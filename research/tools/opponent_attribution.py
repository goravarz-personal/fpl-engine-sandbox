"""Attribute archived opponent decision differences without using outcomes."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from fpl_engine.input_archive import read_input_archive
from fpl_engine.opponent_components import component_forecasts
from fpl_engine.scoring import Outcome, autosubs
from fpl_engine.transfers import sale_price
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.opponent_components import compare_decisions


def decomposition(recent, opponent):
    """Contrast the hold policies, then subtract their separate free-move increments."""
    held = opponent["hold"] - recent["hold"]
    transfer = (opponent["free_allowed"] - opponent["hold"]) - (
        recent["free_allowed"] - recent["hold"])
    return {"hold_policy_difference": held, "difference_in_free_move_lifts": transfer,
            "total_free_policy_difference": held + transfer}


def projected_parts(plan, points, positions, absent):
    xi, captain, vice = plan["xi"], plan["captain"], plan["vice"]
    outcomes = {p: Outcome(positions[p], 0, p not in absent) for p in (*xi, *plan["bench"])}
    changes = autosubs(xi, plan["bench"], outcomes)
    return {
        "xi": sum(points[p] for p in xi if p not in absent),
        "bench": sum(points[p] for _, p in changes),
        "captain": points[captain] if captain not in absent else 0,
        "vice": points[vice] if captain in absent and vice not in absent else 0,
        "hits": -plan["hits"],
    }


def affordable_swaps(owned, market, bank):
    """Count legal one-for-one options at the archived market, including club limits."""
    clubs = Counter(market[p].club for p in owned)
    return sum(
        candidate.price_tenths <= bank + sale_price(paid, market[p].price_tenths)
        and candidate.position == market[p].position
        and (clubs[candidate.club] < 3 or candidate.club == market[p].club)
        for p, paid in owned.items()
        for candidate in market.values()
        if candidate.buyable and candidate.player_id not in owned
    )


def run():
    snapshot, captures = read_input_archive(GW14, SHA14)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    a, b, *_ = component_forecasts(snapshot, captures)
    decisions = compare_decisions(snapshot, bootstrap, a, b)
    names = ("recent_five", "opponent_components")
    points = {name: {row.player.player_id: row.weekly_points[0] for row in forecasts}
              for name, forecasts in zip(names, (a, b))}
    positions = {item.player.player_id: item.player.position for item in a}
    candidates = {item.player.player_id for item in a if item.player.buyable}
    ranked = {name: sorted((p for p in candidates if vector[p] is not None),
                           key=lambda p: (-vector[p], p)) for name, vector in points.items()}
    ranks = {name: {p: i for i, p in enumerate(order, 1)} for name, order in ranked.items()}
    upside = {
        "both_top_20": len(set(ranked[names[0]][:20]) & set(ranked[names[1]][:20])),
        "projected_at_least_seven": {
            name: [p for p in ranked[name] if points[name][p] >= 7] for name in names},
    }
    policies = decisions["policies"]
    squad_path = Path("examples/hypothetical-gw14-squad.json")
    rules_path = Path("configs/official-2026-27.json")
    squad = json.loads(squad_path.read_bytes())
    transfer_cap = json.loads(rules_path.read_bytes())["free_transfer_cap"]
    market = {entry.player.player_id: entry.player for entry in a}
    for options in policies.values():
        for plan in options.values():
            plan["next_free_transfers"] = min(
                transfer_cap, max(0, decisions["initial_free_transfers"] - len(plan["in"])) + 1
            )
            owned = dict(squad["purchase_prices"])
            for p in plan["out"]:
                del owned[p]
            owned.update((p, market[p].price_tenths) for p in plan["in"])
            plan["affordable_single_swaps_at_archived_prices"] = affordable_swaps(
                owned, market, plan["ending_bank_tenths"]
            )
    captains = sorted({plan["captain"] for options in policies.values() for plan in options.values()})
    comparisons = []
    for absent in [[], *([p] for p in captains), captains]:
        for model, vector in points.items():
            cells = {name: {key: projected_parts(plan, vector, positions, absent)
                            for key, plan in options.items()} for name, options in policies.items()}
            terms = {part: decomposition(*({key: cell[part] for key, cell in cells[name].items()}
                                           for name in names))
                     for part in cells[names[0]]["hold"]}
            comparisons.append({"assumed_absent": absent, "scoring_model": model,
                                "parts_by_policy": cells, "opponent_minus_recent": terms})
    return {
        "classification": "Archived projections and hypothetical absences; no prediction or decision validation",
        "week": snapshot.week, "deadline": snapshot.deadline.isoformat(), "input_sha256": SHA14,
        "source_timestamps": {key: value[1].available_at.isoformat() for key, value in captures.items()},
        "squad_sha256": sha256(squad_path.read_bytes()).hexdigest(),
        "rules_sha256": sha256(rules_path.read_bytes()).hexdigest(),
        "initial_squad": squad, "chip_policy": "none",
        "players": [
            {"player_id": p, "position": position, "buyable": p in candidates,
             "points": {name: vector[p] for name, vector in points.items()},
             "buyable_rank": {name: rank.get(p) for name, rank in ranks.items()}}
            for p, position in sorted(positions.items())],
        "upside_diagnostics": upside, "decisions": decisions, "comparisons": comparisons,
    }


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), sort_keys=True))
