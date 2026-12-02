"""Fixed-choice bench and captain counterfactuals, plus a no-chip budget stress test."""
import argparse
from itertools import permutations
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import archive_rows
from fpl_engine.forecast import forecast
from fpl_engine.scoring import Outcome, settle
from fpl_engine.settlement import archived_snapshot
from fpl_engine.simulation import simulate_gameweek
from fpl_engine.transfers import SquadState, optimize
from research.tools.incremental_decisions import evaluate
from research.tools.continuous_ownership import load_calendar, retained_candidates


def captain_pair(starters, scores, appearance):
    return max(permutations(sorted(starters), 2),
               key=lambda pair: scores[pair[0]] + (1 - appearance[pair[0]]) * scores[pair[1]])


def replay(csv, evidence, calendar_files=None):
    raw = pd.read_csv(csv)
    raw = raw[raw.position.isin(("GK", "DEF", "MID", "FWD"))]
    rows = archive_rows(csv)
    evidence = json.loads(evidence.read_bytes())
    if sha256(csv.read_bytes()).hexdigest() != evidence["sha256"]:
        raise ValueError("Player archive differs from the recorded scenario")
    calendar_digests = [sha256(path.read_bytes()).hexdigest() for path in calendar_files] if calendar_files else []
    if calendar_digests != evidence.get("calendar_sha256", []):
        raise ValueError("Calendar files differ from the recorded scenario")
    calendar = load_calendar(*calendar_files) if calendar_files else None
    result = {}
    for round_data in evidence["weeks"]:
        if "status" in round_data["decision"]:
            continue
        week = round_data["week"]
        origin = rows[rows.week == week].deadline_proxy.iloc[0]
        older = rows[(rows.week < week) & (rows.label_proxy < origin)]
        appearances = older.groupby("id").tail(5).groupby("id").appeared.agg(["sum", "size"])

        def inspect(roster, actual, policies):
            for policy, item in round_data["decision"].items():
                score = policies[policy]
                blank = set(item["confirmed_blank_players"])
                owned = [p for p, _ in item["squad"]]
                if calendar is not None:
                    for p in owned:
                        if week not in calendar[roster.loc[p, "team_name"]]:
                            score[p] = 0
                outcomes = {
                    p: Outcome(roster.loc[p, "role"], 0, False) if p in blank
                    else Outcome(roster.loc[p, "role"], int(actual.loc[p, "points"]),
                                 bool(actual.loc[p, "appeared"]))
                    for p in owned
                }
                starters, bench = tuple(item["starters"]), tuple(item["bench"])
                empirical = {p: 0 if p in blank else appearances.loc[p, "sum"] / appearances.loc[p, "size"]
                             for p in owned}
                shrunk = {p: 0 if p in blank else (appearances.loc[p, "sum"] + 1) / (appearances.loc[p, "size"] + 2)
                          for p in owned}
                ratings = [p for p in starters if p not in blank]

                def score_lineup(order, captain, vice):
                    return settle(starters, order, captain, vice, outcomes, hit_points=item["hits"])

                official = score_lineup(bench, item["captain"], item["vice"])
                if official.points != item["net"]:
                    raise ValueError("Stored ownership decision and outcomes disagree")
                reversed_bench = score_lineup(tuple(reversed(bench)), item["captain"], item["vice"])
                pair = captain_pair(starters, score, shrunk)
                vice_aware = score_lineup(bench, *pair)
                summary = {"week": week, "net": official.points,
                           "forecast_bench_points": sum(score[p] for p in bench),
                           "realized_bench_points": sum(outcomes[p].points for p in bench),
                           "starter_absences": sum(not outcomes[p].appeared for p in starters),
                           "reverse_bench_delta": reversed_bench.points - official.points,
                           "appearance_pair_delta": vice_aware.points - official.points,
                           "appearance_pair_changed": pair != (item["captain"], item["vice"]),
                           "evaluated_starters": len(ratings),
                           "absence_brier_raw": mean((empirical[p] - outcomes[p].appeared) ** 2 for p in ratings),
                           "absence_brier_shrunk": mean((shrunk[p] - outcomes[p].appeared) ** 2 for p in ratings)}
                result.setdefault(policy, []).append(summary)
            return {}

        carry = (lambda previous, history, origin: retained_candidates(previous, history, origin, calendar)
                 ) if evidence.get("stale_price_after_blank") else None
        evaluate(rows, raw, week, decision_rule=inspect, candidate_rule=carry)
    return result


def budget():
    _, digest, snapshot = archived_snapshot(Path("experiments/prospective/2026-27-gw14"))
    forecasts = forecast(start_week=snapshot.week, deadline=snapshot.deadline,
                         players_captured_at=snapshot.players_captured_at,
                         fixtures_captured_at=snapshot.fixtures_captured_at,
                         players=snapshot.players, fixtures=snapshot.fixtures,
                         covered_weeks=snapshot.covered_weeks, history=snapshot.history, forecast_weeks=1)
    forecasts = tuple(row for row in forecasts if row.weekly_points[0] is not None)
    projected = {row.player.player_id: row.weekly_points[0] for row in forecasts}
    scenarios = simulate_gameweek(snapshot, draws=400, seed=42)
    result = {}
    for name, all_players in (("starting_xi", False), ("full_squad", True)):
        choice = optimize(forecasts, SquadState((), 1000, 15), 1, free_transfer_cap=15,
                          _draft=True, bench_boost=all_players)
        starters, = choice.weekly_lineups
        owned = dict(choice.state.purchase_prices)
        bench = tuple(sorted(owned.keys() - set(starters), key=lambda p: (-projected[p], p)))
        captain, vice = sorted(starters, key=lambda p: (-projected[p], p))[:2]
        settles = [settle(starters, bench, captain, vice, outcomes) for _, outcomes in scenarios]
        result[name] = {"projected_xi": sum(projected[p] for p in starters),
                        "projected_bench": sum(projected[p] for p in bench),
                        "bench_spend_tenths": sum(owned[p] for p in bench),
                        "bank_tenths": choice.state.bank_tenths,
                        "simulated_mean_net_without_chip": mean(row.points for row in settles)}
    return {"archive_sha256": digest, "draws": 400, "seed": 42, "policies": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--calendar-files", nargs=2, type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps({"classification": "Retrospective fixed-decision audit and empirical synthetic stress test",
                          "retrospective": replay(args.csv, args.evidence, args.calendar_files), "budget": budget()}, indent=2))
