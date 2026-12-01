"""Measure same-club forecast error dependence on retrospective player rows."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def club_dependence(panel):
    results = []
    rng = np.random.default_rng(42)
    for season, season_rows in panel.groupby("season"):
        for model in ("champion_error", "challenger_error"):
            frame = season_rows.dropna(subset=[model]).copy()
            frame["centered"] = frame[model] - frame.groupby(["week", "role"])[model].transform("mean")
            draw = frame.centered.to_numpy(copy=True)
            codes = pd.factorize(pd.MultiIndex.from_frame(frame[["week", "club"]]))[0]
            group_counts = np.bincount(codes)
            pair_count = np.sum(group_counts * (group_counts - 1))
            squares = np.dot(draw, draw)

            def aligned(values):
                totals = np.bincount(codes, weights=values)
                return float((np.dot(totals, totals) - squares) / pair_count)

            ordinary = aligned(draw)
            thresholds = []
            groups = tuple(frame.groupby(["week", "role"]).indices.values())
            for _ in range(500):
                shuffled = draw.copy()
                for idx in groups:
                    shuffled[idx] = rng.permutation(draw[idx])
                thresholds.append(aligned(shuffled))
            results.append(dict(season=season, model=model, rows=len(frame),
                                paired_players=int(pair_count), within_club_covariance=ordinary,
                                shuffled_p025=np.quantile(thresholds, .025),
                                shuffled_p975=np.quantile(thresholds, .975)))
    return pd.DataFrame(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = club_dependence(pd.read_csv(args.panel))
    report.to_csv(args.output, index=False)
    print(report.to_string(index=False))


if __name__ == "__main__":
    main()
