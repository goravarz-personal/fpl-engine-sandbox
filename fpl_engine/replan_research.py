"""Compare same-state paid, free and hold paths that replan at later deadlines."""

import argparse
from functools import lru_cache
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates, score_decision
from fpl_engine.forecast import Forecast, Player
from fpl_engine.research import dataset
from fpl_engine.rolling_research import club_schedule, rolling_weekly_points
from fpl_engine.transfers import draft_squad, optimize


def matched_totals(paths):
    """Yield only fully observed, equally long settlement windows."""
    for weeks in (1, 3, 5):
        if all(len(scores) >= weeks for scores in paths.values()):
            yield {
                "scored_calendar_weeks": weeks,
                **{branch: sum(scores[:weeks]) for branch, scores in paths.items()},
            }


def run(root, output, *, only_season=None):
    output.mkdir(parents=True, exist_ok=True)
    diagnostics, comparisons = [], []
    with threadpool_limits(limits=2):
        data = dataset(root)
        for season, (_, weeks) in SPLITS.items():
            if only_season is not None and season != only_season:
                continue
            calendar = club_schedule(root, season)
            local = data[data.season == season]
            origins = {}
            for week in weeks:
                target = local[local.week == week].copy()
                deadline = target.deadline.iloc[0]
                prior = local[(local.deadline < deadline) & (local.label_proxy < deadline) & local.points.notna()]
                add_rates(target, prior)
                matched = prior[prior.club == prior.actual_club]
                form = matched.groupby("id", sort=False).tail(5).groupby("id")[["points", "fixture_count"]].sum()
                roles = matched.groupby("role")[["points", "fixture_count"]].sum()
                means = roles.points / roles.fixture_count.replace(0, float("nan"))
                target["prior"] = target.role.map(means)
                target["rate"] = target.id.map(form.points / form.fixture_count.replace(0, float("nan"))).fillna(target.prior)
                origins[week] = target.set_index("id", drop=False)

            @lru_cache(maxsize=256)
            def choose(origin, state, mode, games):
                table = origins[origin]
                window = min(8, 39 - origin)
                forecasts = tuple(Forecast(Player(r.id, r.club, r.role, r.price),
                    rolling_weekly_points(r.rate, r.prior, calendar.get(r.club, ()), origin, window, games))
                    for r in table.itertuples())
                limit = state.free_transfers if mode == "free" else 0 if mode == "hold" else 15
                choice = optimize(forecasts, state, window, max_transfers=limit)
                points = {f.player.player_id: f.weekly_points[0] for f in forecasts}
                final = score_decision(table, points, choice, "top", choice.hit_points)
                value = choice.state.bank_tenths + sum(int(table.at[p, "price"]) for p, _ in choice.state.purchase_prices)
                return choice, final, value

            first = origins[weeks.start]
            baseline = draft_squad(tuple(Forecast(Player(r.id, r.club, r.role, r.price), (r.recent5,))
                                         for r in first.itertuples()), 1000)
            for origin in weeks:
                for games in (3, 5):
                    paid, _, _ = choose(origin, baseline, "paid", games)
                    if paid.hit_points == 0:
                        continue
                    running = {}
                    for branch in ("paid", "free", "hold"):
                        state = baseline
                        running[branch] = []
                        for week in range(origin, min(origin + games, weeks.stop)):
                            choice, score, value = choose(week, state, branch if week == origin else "free", games)
                            if score is None:
                                break
                            state = choice.state
                            running[branch].append(score.points)
                            diagnostics.append({
                                "season": season, "origin": origin, "planning_club_games": games,
                                "week": week, "branch": branch, "net": score.points,
                                "gross": score.points + choice.hit_points, "hits": choice.hit_points,
                                "transfers": len(choice.incoming), "bank_tenths": state.bank_tenths,
                                "market_value_including_bank_tenths": value, "free_transfers": state.free_transfers,
                            })
                    for totals in matched_totals(running):
                        comparisons.append({
                            "season": season, "origin": origin, "planning_club_games": games,
                            **totals,
                        })
                free, _, _ = choose(origin, baseline, "free", 5)
                baseline = free.state
                print(f"{season} GW{origin}: {len(comparisons)} matched windows", flush=True)
    pd.DataFrame(diagnostics).to_csv(output / "weeks.csv", index=False)
    table = pd.DataFrame(comparisons)
    table.to_csv(output / "pairs.csv", index=False)
    if not table.empty:
        table["delta"] = table.paid - table.free
        report = table.groupby(["season", "planning_club_games", "scored_calendar_weeks"]).delta.agg(["size", "sum", "mean"])
        report.to_csv(output / "summary.csv")
        print(report.to_string())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--season", choices=SPLITS)
    args = parser.parse_args()
    run(args.data, args.output, only_season=args.season)


if __name__ == "__main__":
    main()
