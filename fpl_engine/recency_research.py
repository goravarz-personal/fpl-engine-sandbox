"""Test fixed incremental form adjustments with chronological origins."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates, weekly_policies
from fpl_engine.forecast import ROLE_FORM_WEEKS
from fpl_engine.research import dataset


def adjust(table, prior):
    groups = {key: rows.tail(10) for key, rows in prior.groupby("id", sort=False)}
    for index, row in table.iterrows():
        history = groups.get(row.id)
        base = row.recent5
        if history is None:
            table.loc[index, ["ewma", "role_window", "regime_blend", "incremental"]] = base
            continue
        points = history.points.to_numpy(dtype=float)
        minutes = history.minutes.to_numpy(dtype=float)
        weights = 0.8 ** np.arange(len(points) - 1, -1, -1)
        ewma = np.average(points, weights=weights)
        window = points[-ROLE_FORM_WEEKS[row.role]:].mean()
        older = minutes[:-2]
        recent = minutes[-2:]
        active_change = len(older) >= 3 and abs(recent.mean() - older.mean()) >= 30
        regime = 0.75 * base + 0.25 * points[-2:].mean() if active_change else base
        table.loc[index, ["ewma", "role_window", "regime_blend", "incremental"]] = (
            ewma, window, regime, 0.8 * base + 0.2 * ewma,
        )
    return table


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    models = ("recent5", "ewma", "role_window", "regime_blend", "incremental")
    stats, weekly = [], []
    with threadpool_limits(limits=2):
        data = dataset(root)
        for season, (validation, evaluation) in SPLITS.items():
            local = data[data.season == season]
            batch = []
            for week in (*validation, *evaluation):
                frame = local[local.week == week].copy()
                origin = frame.deadline.iloc[0]
                known = local[(local.week < week) & (local.label_proxy < origin) & local.points.notna()]
                if known.empty:
                    known = data[(data.deadline < origin) & (data.label_proxy < origin) & data.points.notna()].assign(id=-1)
                add_rates(frame, known)
                batch.append(adjust(frame, known))
            frames = pd.concat(batch, ignore_index=True)
            for split, subset in (("validation", validation), ("observed", evaluation)):
                report = frames[frames.week.isin(subset) & frames.points.notna()]
                for role, population in report.groupby("role"):
                    for model in models:
                        error = population[model] - population.points
                        high = population.nlargest(max(1, len(population)//10), model)
                        stats.append(dict(season=season, split=split, role=role, model=model, rows=len(population),
                                          mae=error.abs().mean(), rmse=np.sqrt(error.pow(2).mean()),
                                          selected_top_bias=(high[model]-high.points).mean()))
            decisions, _ = weekly_policies(frames, evaluation,
                {model: (model, 1, "free", "top") for model in models}, free_cap=5)
            weekly.append(decisions.assign(season=season))
    pd.DataFrame(stats).to_csv(output / "player-metrics.csv", index=False)
    decisions = pd.concat(weekly)
    decisions.to_csv(output / "weeks.csv", index=False)
    totals = decisions.groupby(["season","policy"])[["gross","hits","net","captain_bonus"]].sum()
    totals.to_csv(output / "summary.csv")
    print(totals.to_string())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.data, args.output)


if __name__ == "__main__":
    main()
