"""Offline premium-budget sensitivity on the public GW14 hypothetical squad."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import NoLegalPlan, optimize, sale_price
from research.tools.appearance_checkpoint import GW14, SHA14


def buyback(vectors, carried, premium, price_rules):
    """One next-round move at frozen marks, using basis-aware replacement sales."""
    try:
        hold = optimize(vectors, carried, 1, max_transfers=0, include_captain=True,
                        **price_rules)
        acquire = optimize(vectors, carried, 1, max_transfers=1, include_captain=True,
                           require_roster=frozenset({premium}), **price_rules)
    except NoLegalPlan:
        return {"status": "no_legal_one_move_at_captured_prices"}
    market = {v.player.player_id: v.player for v in vectors}
    basis = dict(carried.purchase_prices)
    outgoing, = acquire.outgoing
    sale = sale_price(basis[outgoing], market[outgoing].price_tenths)
    return {
        "status": "feasible", "outgoing": outgoing, "replacement_sale_tenths": sale,
        "premium_price_tenths": market[premium].price_tenths, "bank_after_tenths": acquire.state.bank_tenths,
        "maximum_affordable_price_tenths_with_same_sale": carried.bank_tenths + sale,
        "hit_points": acquire.hit_points,
        "next_round_projected_net_delta_vs_hold": acquire.net_expected_points - hold.net_expected_points,
    }


def compare(snapshot, vectors, state, player_id, horizon, rules, *, joint_captains=False):
    """Carry the same fixed ownership continuation and score each week's captain."""
    market = {v.player.player_id: v.player for v in vectors}
    paid = dict(state.purchase_prices)
    unlimited = replace(state, free_transfers=15)
    options = {}
    for label, params in (
        ("ordinary", {}),
        ("unrestricted", {}),
        ("included", {"require_roster": frozenset({player_id})}),
        ("excluded", {"exclude_roster": frozenset({player_id})}),
    ):
        ordinary = label == "ordinary"
        start = state if ordinary else unlimited
        decision = optimize(vectors, start, horizon, include_captain=True,
                            include_future_captains=joint_captains,
                            free_transfer_cap=rules.free_transfer_cap if ordinary else 15,
                            hit_cost=rules.hit_cost,
                            max_transfers=state.free_transfers if ordinary else 15, **params)
        roster = dict(decision.state.purchase_prices)
        points = {row.player.player_id: row.weekly_points for row in vectors}
        captain, vice = select_captains(decision.weekly_lineups[0], vectors, snapshot)
        weekly = []
        for offset, lineup in enumerate(decision.weekly_lineups):
            # The first week uses the common operational armband policy. Later
            # weeks use the same highest-projected XI player on every path.
            armband = captain if offset == 0 else max(lineup, key=lambda pid: (points[pid][offset], -pid))
            weekly.append({
                "xi": lineup, "captain": armband,
                "xi_points": sum(points[pid][offset] for pid in lineup),
                "captain_points": points[armband][offset],
            })
        next_transfers = decision.state.free_transfers if ordinary else state.free_transfers
        next_buyback = None
        if horizon > 1 and player_id not in roster:
            shifted = tuple(replace(row, weekly_points=row.weekly_points[1:]) for row in vectors)
            carried = replace(decision.state, free_transfers=next_transfers)
            next_buyback = buyback(shifted, carried, player_id, {
                "free_transfer_cap": rules.free_transfer_cap, "hit_cost": rules.hit_cost
            })
        options[label] = {
            "roster": sorted(roster.items()), "incoming": decision.incoming, "outgoing": decision.outgoing,
            "bank_tenths": decision.state.bank_tenths,
            "next_free_transfers": next_transfers, "frozen_price_buyback": next_buyback,
            "hits": decision.hit_points, "vice": vice,
            "reacquisition_cash_shortfall_before_sales_tenths": (
                max(0, market[player_id].price_tenths - decision.state.bank_tenths)
                if player_id not in roster else None
            ),
            "weekly": weekly,
            "projected_net": sum(row["xi_points"] + row["captain_points"] for row in weekly) - decision.hit_points,
        }
    player = market[player_id]
    return {
        "purchase_tenths": paid.get(player_id), "market_tenths": player.price_tenths,
        "sale_tenths": sale_price(paid[player_id], player.price_tenths) if player_id in paid else None,
        "options": options,
    }


def ownership_cases(snapshot, state, player_id):
    market = {p.player_id: p for p in snapshot.players}
    premium = market[player_id]
    paid = dict(state.purchase_prices)
    inputs = {"original_hypothetical": state}
    if player_id not in paid:
        candidates = [pid for pid in paid if market[pid].position == premium.position]
        if candidates:
            outgoing = min(candidates, key=lambda pid: (market[pid].price_tenths, pid))
            bank = state.bank_tenths + sale_price(paid[outgoing], market[outgoing].price_tenths) - premium.price_tenths
            new_paid = {pid: cost for pid, cost in paid.items() if pid != outgoing}
            new_paid[player_id] = premium.price_tenths
            if bank >= 0 and sum(market[pid].club == premium.club for pid in new_paid) <= 3:
                inputs["hypothetical_preowned_at_market"] = replace(
                    state, bank_tenths=bank, purchase_prices=tuple(sorted(new_paid.items()))
                )
    return inputs


def run(player_id=None, *, joint_captains=False):
    snapshot, receipts = read_input_archive(GW14, SHA14)
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    rules = rules_from(json.loads(Path("configs/official-2026-27.json").read_bytes()), bootstrap)
    state, _ = manual_state(json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes()),
                            rules, snapshot.week)
    if player_id is None:
        player_id, = [row["id"] for row in bootstrap["elements"] if row["second_name"] == "Haaland"]
    inputs = ownership_cases(snapshot, state, player_id)
    origins = {}
    for games in (3, 5):
        vectors, _, _, _, _, days, _ = operational_forecasts(snapshot, receipts, bootstrap, rules, games)
        origins[games] = (vectors, days)
    origins[1] = (vectors, 1)
    cases = {name: {"bank_tenths": squad.bank_tenths, "purchase_prices": squad.purchase_prices,
                    "windows": {games: compare(snapshot, forecasts, squad, player_id, days, rules,
                                                   joint_captains=joint_captains)
                                for games, (forecasts, days) in origins.items()}}
             for name, squad in inputs.items()}
    return {"classification": "Archived forecast sensitivity, fixed ownership", "source_sha256": SHA14,
            "player_id": player_id, "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player-id", type=int, help="official player ID, defaults to Haaland")
    parser.add_argument("--joint-captains", action="store_true", help="optimize later captain bonuses")
    args = parser.parse_args()
    print(json.dumps(run(args.player_id, joint_captains=args.joint_captains),
                     sort_keys=True, separators=(",", ":")))
