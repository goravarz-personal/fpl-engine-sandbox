"""Evaluate validation-fit calibration targeted at forecast-selected players."""

import argparse
from pathlib import Path

import pandas as pd
from sklearn.isotonic import IsotonicRegression
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates, paired_interval, weekly_policies
from fpl_engine.position_research import point_predictions, top_tail
from fpl_engine.research import dataset


def calibrate(frame, validation):
    """Fit monotone role calibration using weighted validation predictions only."""
    origin = frame[frame.week.isin(validation)].dropna(subset=["points", "direct_points"])
    result = frame.copy()
    for position, group in origin.groupby("role"):
        candidates = result.role == position
        model_input = result.loc[candidates, "direct_points"]
        high = group.direct_points >= group.direct_points.quantile(0.85)
        for name, sample in (("uniform", None), ("selection_weighted", 1 + 4 * high.astype(int))):
            curve = IsotonicRegression(out_of_bounds="clip").fit(
                group.direct_points, group.points, sample_weight=sample,
            )
            result.loc[candidates, name] = curve.predict(model_input)
    return result


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    details, scores, tails = [], [], []
    policies = {
        "champion": ("recent5", 1, "free", "top"),
        "direct": ("direct_points", 1, "free", "top"),
        "uniform": ("uniform", 1, "free", "top"),
        "selection_weighted": ("selection_weighted", 1, "free", "top"),
    }
    with threadpool_limits(limits=2):
        source = dataset(root)
        for season, (validation, evaluation) in SPLITS.items():
            predictions = []
            for week in (*validation, *evaluation):
                frame = source[(source.season == season) & (source.week == week)].copy()
                if frame.empty:
                    continue
                origin = frame.deadline.iloc[0]
                prior = source[(source.deadline < origin) & (source.label_proxy < origin)
                               & source.points.notna()]
                local = prior[prior.season == season]
                add_rates(frame, local if not local.empty else prior.assign(id=-1))
                _, predicted = point_predictions(prior, frame)
                frame["direct_points"] = predicted.direct_points
                frame["conditional_points"] = predicted.conditional_points
                predictions.append(frame)
            frame = calibrate(pd.concat(predictions, ignore_index=True), validation)
            week_rows, _ = weekly_policies(frame, evaluation, policies, free_cap=5)
            details.append(week_rows.assign(season=season))
            paired = week_rows.pivot(index="week", columns="policy", values="net").dropna()
            for policy in policies:
                delta = paired[policy] - paired.champion
                low, high = paired_interval(delta.to_numpy())
                scores.append({"season": season, "policy": policy, "weeks": len(delta),
                               "net": paired[policy].sum(), "delta": delta.sum(),
                               "weekly_delta_low": low, "weekly_delta_high": high})
            for split, weeks in (("validation_fit", validation), ("evaluation", evaluation)):
                target = frame[frame.week.isin(weeks)]
                for field in ("direct_points", "uniform", "selection_weighted"):
                    working = target.assign(conditional_points=target[field])
                    for row in top_tail(working, split):
                        if row["model"] == "conditional_points":
                            tails.append({**row, "season": season, "model": field})
    pd.concat(details, ignore_index=True).to_csv(output / "weeks.csv", index=False)
    pd.DataFrame(tails).to_csv(output / "top-tail.csv", index=False)
    report = pd.DataFrame(scores)
    report.to_csv(output / "summary.csv", index=False)
    print(report.to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.data, args.output)


if __name__ == "__main__":
    main()
