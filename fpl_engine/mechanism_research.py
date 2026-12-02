"""Decompose matched retrospective decision differences into legal counterfactuals."""

import argparse
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates
from fpl_engine.forecast import Forecast, Player
from fpl_engine.position_research import point_predictions
from fpl_engine.research import dataset
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import draft_squad, optimize


def entries(table, column):
    return tuple(Forecast(Player(r.id, r.club, r.role, r.price), (getattr(r, column),))
                 for r in table.itertuples())


def evaluate(table, squad, xi, captain_column, bench_column):
    rank = lambda ids, col: tuple(sorted(ids, key=lambda i: (-table.at[i, col], i)))
    bench = rank(set(dict(squad.purchase_prices)) - set(xi), bench_column)
    captain, vice = rank(xi, captain_column)[:2]
    labels = table.loc[list(xi) + list(bench)]
    if labels.points.isna().any():
        raise ValueError("Missing score for controlled squad")
    outcomes = {p.id: Outcome(p.role, int(p.points), bool(p.appeared)) for p in labels.itertuples()}
    score = settle(xi, bench, captain, vice, outcomes)
    starting = int(table.loc[list(xi)].points.sum())
    return score.points, starting, score.captain_bonus, score.points - starting - score.captain_bonus


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    decisions, players = [], []
    with threadpool_limits(limits=2):
        data = dataset(root)
        for season, (_, weeks) in SPLITS.items():
            champion = challenger = None
            for week in weeks:
                table = data[(data.season == season) & (data.week == week)].copy()
                deadline = table.deadline.iloc[0]
                training = data[(data.deadline < deadline) & (data.label_proxy < deadline) & data.points.notna()]
                prior = training[training.season == season]
                add_rates(table, prior)
                _, predictions = point_predictions(training, table)
                table["candidate"] = predictions.conditional_points
                table = table.set_index("id", drop=False)
                table["champion_error"] = table.recent5 - table.points
                table["challenger_error"] = table.candidate - table.points
                table["price_band"] = pd.cut(table.price, [0, 50, 70, 100, float("inf")]).astype(str)
                table["opponent_band"] = pd.cut(table.opp_xga, [-float("inf"), 1.15, 1.6, float("inf")]).astype(str)
                players.append(table[["season", "week", "id", "club", "role", "price_band",
                                      "opponent_band", "home_share", "minutes_mean", "points", "recent5",
                                      "candidate", "champion_error", "challenger_error"]])
                a, b = entries(table, "recent5"), entries(table, "candidate")
                if champion is None:
                    champion = challenger = draft_squad(a, 1000)
                base = optimize(a, champion, 1, max_transfers=champion.free_transfers)
                alt = optimize(b, challenger, 1, max_transfers=challenger.free_transfers)
                control = optimize(a, alt.state, 1, max_transfers=0)
                common, model = "recent5", "candidate"
                stages = [
                    ("champion", base.state, base.weekly_lineups[0], common, common),
                    ("swap_squad", alt.state, control.weekly_lineups[0], common, common),
                    ("swap_xi", alt.state, alt.weekly_lineups[0], common, common),
                    ("swap_captain", alt.state, alt.weekly_lineups[0], model, common),
                    ("swap_bench", alt.state, alt.weekly_lineups[0], model, model),
                ]
                previous = None
                for label, squad, xi, cap, bench in stages:
                    net, starters, bonus, autosubs = evaluate(table, squad, xi, cap, bench)
                    decisions.append(dict(season=season, week=week, stage=label, net=net,
                                          incremental=0 if previous is None else net - previous,
                                          starters=starters, captain_bonus=bonus, autosub_points=autosubs,
                                          hits=0, champion_moves=len(base.incoming), candidate_moves=len(alt.incoming)))
                    previous = net
                champion, challenger = base.state, alt.state
    detail = pd.DataFrame(decisions)
    detail.to_csv(output / "decisions.csv", index=False)
    panel = pd.concat(players, ignore_index=True)
    panel.to_csv(output / "players.csv", index=False)
    grouped_errors(panel).to_csv(output / "grouped-errors.csv", index=False)
    summary = detail.groupby(["season", "stage"])[["net", "incremental"]].sum()
    summary.to_csv(output / "summary.csv")
    print(summary.to_string())



def grouped_errors(players):
    detail = players.copy()
    detail["venue"] = detail.home_share.map(lambda v: "home" if v == 1 else "away" if v == 0 else "mixed/unknown")
    detail["prior_minutes_band"] = pd.cut(detail.minutes_mean, [-1, 30, 60, float("inf")]).astype(str)
    detail["actual_band"] = pd.cut(detail.points, [-float("inf"), 2, 6, float("inf")]).astype(str)
    result = []
    for key in ("role", "price_band", "club", "opponent_band", "venue", "prior_minutes_band", "actual_band"):
        for (season, band), group in detail.groupby(["season", key], observed=True):
            usable = group.dropna(subset=["points", "champion_error", "challenger_error"])
            result.append(dict(season=season, grouping=key, band=band, rows=len(usable),
                               champion_bias=usable.champion_error.mean(),
                               challenger_bias=usable.challenger_error.mean(),
                               champion_mae=usable.champion_error.abs().mean(),
                               challenger_mae=usable.challenger_error.abs().mean()))
    return pd.DataFrame(result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.data, args.output)


if __name__ == "__main__":
    main()
