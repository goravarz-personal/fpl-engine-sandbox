"""Stress-test matched weekly net points under temporal dependence."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def paired_risk(weeks, baseline, *, seed=42, draws=4000):
    """Use contiguous week blocks and leave-one-week-out totals diagnostically."""
    rows = []
    for season, detail in weeks.groupby("season"):
        table = detail.pivot(index="week", columns="policy", values="net").sort_index()
        for policy in table.columns:
            paired = table[[baseline, policy]].dropna().to_numpy()
            deltas = paired[:, 1] - paired[:, 0]
            n = len(deltas)
            if n == 0:
                continue
            roll = deltas.sum() - deltas
            result = {
                "season": season, "policy": policy, "matched_weeks": n,
                "net_delta": deltas.sum(), "worst_week": deltas.min(),
                "leave_one_out_low": roll.min(), "leave_one_out_high": roll.max(),
                "block_length": None, "block_weekly_delta_low": None, "block_weekly_delta_high": None,
                "bootstrap_fraction_negative": None,
            }
            # Adjacency is defined over matched GWs, and missing weeks are never bridged.
            labels = table[[baseline, policy]].dropna().index.to_numpy()
            length = min(3, n - 1)
            if length >= 2:
                indices = np.arange(n - length + 1)[:, None] + np.arange(length)
                eligible = indices[np.all(np.diff(labels[indices], axis=1) == 1, axis=1)]
                if len(eligible) >= 2:
                    rng = np.random.default_rng(seed)
                    blocks = eligible[rng.integers(len(eligible), size=(draws, (n + length - 1) // length))]
                    sampled = deltas[blocks.reshape(draws, -1)[:, :n]].mean(axis=1)
                    low, high = np.quantile(sampled, [0.025, 0.975])
                    result.update(block_length=length, block_weekly_delta_low=low, block_weekly_delta_high=high,
                                  bootstrap_fraction_negative=(sampled < 0).mean())
            rows.append(result)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weeks", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", default="champion")
    args = parser.parse_args()
    result = paired_risk(pd.read_csv(args.weeks), args.baseline)
    result.to_csv(args.output, index=False)
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
