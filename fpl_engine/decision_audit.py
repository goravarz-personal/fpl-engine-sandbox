"""Research-only comparisons of first moves with common continuation and scoring."""
from dataclasses import replace
from itertools import permutations
from math import sqrt
from statistics import mean, stdev

from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import Forecast
from fpl_engine.planning import plan_sequence
from fpl_engine.scoring import choose_captains, settle
from fpl_engine.simulation import simulate_gameweek
from fpl_engine.transfers import NoLegalPlan


def common_continuation(alternatives, moves, baseline, forecasts, snapshot, rules):
    """Compare first moves using the same free-only replan and scoring thereafter."""
    remaining = len(forecasts[0].weekly_points) - 1
    tail = tuple(Forecast(row.player, row.weekly_points[1:]) for row in forecasts)
    cached = {}
    scores = {}
    for name, move in moves.items():
        first = alternatives[name]["expected_net"]
        terminal = move.state
        future, continuation = [], []
        if remaining:
            if move.state not in cached:
                try:
                    cached[move.state] = plan_sequence(
                        tail, move.state, remaining, free_only=True, include_captain=True,
                        free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost,
                    )
                except NoLegalPlan:
                    cached[move.state] = None
            path = cached[move.state]
            if path is None:
                scores[name] = {"status": "continuation_infeasible", "immediate_expected_net": first}
                continue
            terminal = path.weeks[-1].state
            for offset, step in enumerate(path.weeks, 1):
                xi = step.weekly_lineups[0]
                shifted = tuple(Forecast(r.player, r.weekly_points[offset:]) for r in forecasts)
                next_snapshot = replace(snapshot, week=snapshot.week + offset)
                captain, _ = select_captains(xi, shifted, next_snapshot)
                points = {row.player.player_id: row.weekly_points[0] for row in shifted}
                net = sum(points[p] for p in xi) + points[captain] - step.hit_points
                future.append(net)
                continuation.append({"week": next_snapshot.week, "in": step.incoming, "out": step.outgoing,
                                     "purchase_prices": step.state.purchase_prices,
                                     "bank_tenths": step.state.bank_tenths,
                                     "free_transfers": step.state.free_transfers, "expected_net": net})
        scores[name] = {"status": "feasible", "immediate_expected_net": first, "future_expected_net": future,
                        "cumulative_expected_net": first + sum(future), "continuation": continuation,
                        "immediate_hits": move.hit_points,
                        "terminal_free_transfers": terminal.free_transfers, "terminal_bank": terminal.bank_tenths}
    eligible = [name for name in scores if scores[name]["status"] == "feasible"]
    challenger = max(eligible, key=lambda name: (scores[name]["cumulative_expected_net"],
                                                  scores[name]["immediate_expected_net"],
                                                  scores[name]["terminal_free_transfers"],
                                                  -len(moves[name].incoming)), default=None)
    return {"baseline": baseline, "rolling_challenger": challenger, "alternatives": scores,
            "classification": "Uncalibrated point projections at one deadline; no promotion"}


def scenario_audit(snapshot, alternatives, baseline, *, draws=200, seed=42, unavailable=frozenset()):
    """Explore scoring sensitivity under common prior-only empirical outcomes."""
    try:
        selection = simulate_gameweek(snapshot, draws=draws, seed=seed)
        scenarios = simulate_gameweek(snapshot, draws=draws, seed=seed + 1)
    except ValueError as error:
        return {"status": "unavailable", "reason": str(error)}

    if unavailable:
        def enforce(sample):
            return tuple((weight, {p: replace(outcome, points=0, appeared=False)
                                   if p in unavailable else outcome for p, outcome in outcomes.items()})
                         for weight, outcomes in sample)

        selection, scenarios = enforce(selection), enforce(scenarios)

    def scores(row, captain, vice, bench, sample=scenarios):
        return [settle(tuple(row["xi"]), bench, captain, vice, outcomes,
                       hit_points=row["hits"]).points for _, outcomes in sample]

    def summarize(values, reference):
        ordered = sorted(values)
        delta = [a - b for a, b in zip(values, reference)]
        return {"mean_net": mean(values), "p10_net": ordered[(draws - 1) // 10],
                "average_paired_delta": mean(delta),
                "paired_delta_mc_standard_error": stdev(delta) / sqrt(draws) if draws > 1 else None,
                "fraction_below_baseline": sum(value < 0 for value in delta) / draws}

    first = alternatives[baseline]
    reference = scores(first, first["captain"], first["vice"], tuple(first["bench"]))
    profiles = {name: summarize(scores(row, row["captain"], row["vice"], tuple(row["bench"])), reference)
                for name, row in alternatives.items() if row["status"] == "feasible"}
    captain, vice = choose_captains(tuple(first["xi"]), selection)
    captain_only = scores(first, captain, vice, tuple(first["bench"]))
    keeper = next(p for p in first["bench"] if scenarios[0][1][p].position == "GK")
    outfield = tuple(p for p in first["bench"] if p != keeper)
    orders = [(keeper, *order) for order in permutations(outfield)]
    bench = max(orders, key=lambda order: sum(scores(first, captain, vice, order, selection)))
    bench_values = scores(first, captain, vice, bench)
    return {"status": "exploratory", "draws_per_split": draws, "selection_seed": seed, "evaluation_seed": seed + 1, "alternatives": profiles,
            "baseline_squad_challenger": {"captain": captain, "vice": vice, "bench": bench,
                                         "captain_mean_delta": mean(captain_only) - mean(reference),
                                         "bench_increment": mean(bench_values) - mean(captain_only)},
            "limitation": "Uncalibrated independent empirical draws; separate seeds share the same historical pool"}
