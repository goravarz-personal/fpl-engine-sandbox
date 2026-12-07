"""Reprice prior premium-policy squads at the next genuine market capture."""

import json
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import NoLegalPlan, SquadState, optimize, sale_price
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.premium_wildcard import buyback, compare, ownership_cases


def fresh_options(snapshot, vectors, carried, rules, premium):
    parameters = {"free_transfer_cap": rules.free_transfer_cap, "hit_cost": rules.hit_cost}
    policies = {"hold": {"max_transfers": 0}, "free": {"max_transfers": carried.free_transfers}}
    if premium not in dict(carried.purchase_prices):
        policies["buy_back"] = {"max_transfers": 1, "require_roster": frozenset({premium})}
    prices = {row.player.player_id: row.player.price_tenths for row in vectors}
    scores = {row.player.player_id: row.weekly_points[0] for row in vectors}
    paid = dict(carried.purchase_prices)
    results = {}
    for label, kwargs in policies.items():
        try:
            decision = optimize(vectors, carried, 1, include_captain=True, **parameters, **kwargs)
        except NoLegalPlan:
            results[label] = {"status": "infeasible"}
            continue
        xi, = decision.weekly_lineups
        captain, vice = select_captains(xi, vectors, snapshot)
        results[label] = {"status": "feasible", "incoming": decision.incoming, "outgoing": decision.outgoing,
                          "sale_tenths": {p: sale_price(paid[p], prices[p]) for p in decision.outgoing},
                          "bank_tenths": decision.state.bank_tenths, "hits": decision.hit_points,
                          "next_free_transfers": decision.state.free_transfers,
                          "captain": captain, "vice": vice, "captain_projection": scores[captain],
                          "projected_net": sum(scores[p] for p in xi) + scores[captain] - decision.hit_points}
    if "buy_back" in results:
        results["buy_back"]["price_sensitivity"] = buyback(vectors, carried, premium, parameters)
    return results


def run():
    start, first = read_input_archive(GW13, SHA13)
    end, second = read_input_archive(GW14, SHA14)
    if (start.season != end.season or end.week != start.week + 1
            or not before_deadline(start.deadline, end.players_captured_at)
            or not before_deadline(start.deadline, end.fixtures_captured_at)):
        raise ValueError("Verified consecutive markets are required")
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    initial_bootstrap = json.loads(first["raw_bootstrap"][0])
    final_bootstrap = json.loads(second["raw_bootstrap"][0])
    rules = rules_from(profile, initial_bootstrap)
    later_rules = rules_from(profile, final_bootstrap)
    state, _ = manual_state(settings | {"current_gameweek": start.week}, rules, start.week)
    premium, = [row["id"] for row in initial_bootstrap["elements"] if row["second_name"] == "Haaland"]
    state = ownership_cases(start, state, premium)["hypothetical_preowned_at_market"]
    initial, *_ = operational_forecasts(start, first, initial_bootstrap, rules, 3)
    later, *_ = operational_forecasts(end, second, final_bootstrap, later_rules, 3)
    opening = compare(start, initial, state, premium, 1, rules)
    results = {}
    for label, route in opening["options"].items():
        carried = SquadState(tuple(tuple(row) for row in route["roster"]), route["bank_tenths"],
                             route["next_free_transfers"])
        results[label] = fresh_options(end, later, carried, later_rules, premium)
    return {"classification": "Archived two-market premium sensitivity, hypothetical ownership",
            "source_sha256": [SHA13, SHA14], "premium": premium,
            "market_tenths": [opening["market_tenths"], next(p.price_tenths for p in end.players if p.player_id == premium)],
            "initial_bank_tenths": state.bank_tenths, "opening": opening, "follow_up": results}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
