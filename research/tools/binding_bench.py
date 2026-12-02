"""Run the predeclared archived-input, synthetic bench-budget experiment."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from fpl_engine.forecast import forecast
from fpl_engine.scoring import settle
from fpl_engine.settlement import archived_snapshot
from fpl_engine.simulation import simulate_gameweek
from fpl_engine.transfers import SquadState, draft_squad, optimize


def affordable_upgrades(players, owned, bank, projected):
    clubs = Counter(players[p].club for p in owned)
    return sum(
        incoming.buyable and incoming.player_id not in owned
        and incoming.position == players[old].position
        and incoming.price_tenths - owned[old] <= bank
        and projected[incoming.player_id] > projected[old]
        and (incoming.club == players[old].club or clubs[incoming.club] < 3)
        for old in owned for incoming in players.values()
    )


def run():
    _, digest, snapshot = archived_snapshot(Path("experiments/prospective/2026-27-gw14"))
    estimates = forecast(start_week=snapshot.week, deadline=snapshot.deadline,
                         players_captured_at=snapshot.players_captured_at,
                         fixtures_captured_at=snapshot.fixtures_captured_at,
                         players=snapshot.players, fixtures=snapshot.fixtures,
                         covered_weeks=snapshot.covered_weeks, history=snapshot.history, forecast_weeks=1)
    estimates = tuple(row for row in estimates if row.weekly_points[0] is not None)
    projected = {r.player.player_id: r.weekly_points[0] for r in estimates}
    players = {r.player.player_id: r.player for r in estimates}
    floor = 1000 - draft_squad(estimates, 1000, policy="budget_hold").bank_tenths
    draws = simulate_gameweek(snapshot, draws=400, seed=42)
    rows = []
    for budget in (floor + 25, floor + 50, floor + 75):
        for label, full in (("starting_xi", False), ("full_squad", True)):
            pick = optimize(estimates, SquadState((), budget, 15), 1, free_transfer_cap=15,
                            _draft=True, bench_boost=full)
            owned = dict(pick.state.purchase_prices)
            bank = pick.state.bank_tenths
            starters, = pick.weekly_lineups
            bench = tuple(sorted(owned.keys() - set(starters), key=lambda p: (-projected[p], p)))
            captain, vice = sorted(starters, key=lambda p: (-projected[p], p))[:2]
            net, subs, extras, absences = [], [], [], []
            for _, outcomes in draws:
                score = settle(starters, bench, captain, vice, outcomes)
                net.append(score.points)
                subs.append(sum(outcomes[p].points for p in score.lineup)
                            - sum(outcomes[p].points for p in starters))
                extras.append(score.captain_bonus)
                absences.append(sum(not outcomes[p].appeared for p in starters))
            rows.append({"cap_tenths": budget, "policy": label, "bank_tenths": bank,
                         "squad": sorted(owned.items()), "starting_xi": starters, "bench": bench,
                         "captain": captain, "vice": vice,
                         "bench_price_tenths": sum(owned[p] for p in bench),
                         "projected_xi": sum(projected[p] for p in starters),
                         "projected_bench": sum(projected[p] for p in bench),
                         "affordable_legal_upgrades": affordable_upgrades(players, owned, bank, projected),
                         "mean_net": mean(net), "mean_autosubs": mean(subs), "mean_captain": mean(extras),
                         "mean_xi_absences": mean(absences), "net_histogram": dict(sorted(Counter(net).items()))})
    return {"classification": "Synthetic budget stress test", "archive_sha256": digest, "seed": 42,
            "draws": 400, "minimum_cost_tenths": floor, "near_binding_threshold_tenths": 3, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
