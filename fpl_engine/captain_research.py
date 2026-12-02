"""Test joint captain and transfer selection against the recent-points champion."""

import argparse
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, build_predictions, paired_interval, weekly_policies
from fpl_engine.research import dataset


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    policies = {
        "champion": ("recent5", 1, "hits", "top"),
        "recent5_joint": ("recent5", 1, "hits", "joint"),
        "recent5_joint_free": ("recent5", 1, "free", "joint"),
        "recent5_free": ("recent5", 1, "free", "top"),
        "blend_shallow_free": ("shallow", 1, "free", "top"),
        "blend_shallow_joint_free": ("shallow", 1, "free", "joint"),
    }
    details, summary = [], []
    with threadpool_limits(limits=2):
        history = dataset(root)
        for season, (validation, evaluation) in SPLITS.items():
            frame, _ = build_predictions(history, season, validation, evaluation)
            frame["shallow"] = 0.75 * frame.recent5 + 0.25 * frame.minutes_adjusted
            weeks, _ = weekly_policies(frame, evaluation, policies, free_cap=5)
            weeks["season"] = season
            details.append(weeks)
            baseline = weeks[weeks.policy == "champion"].set_index("week").net
            for name, group in weeks.groupby("policy"):
                net = group.set_index("week").net
                joined = pd.concat({"policy": net, "champion": baseline}, axis=1).dropna()
                delta = joined.policy - joined.champion
                low, high = paired_interval(delta.to_numpy())
                common = group[group.week.isin(joined.index)]
                summary.append({
                    "season": season, "policy": name, "weeks": len(joined),
                    "net": joined.policy.sum(), "delta": delta.sum(),
                    "hits": common.hits.sum(), "captain_bonus": common.captain_bonus.sum(),
                    "mean_weekly_delta_interval_low": low,
                    "mean_weekly_delta_interval_high": high,
                })
    pd.concat(details, ignore_index=True).to_csv(output / "weeks.csv", index=False)
    report = pd.DataFrame(summary)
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
