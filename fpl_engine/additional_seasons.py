"""Independent-source retrospective audit for the 2023/24 and 2024/25 archives."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import add_rates, paired_interval, weekly_policies
from fpl_engine.research import estimator

SOURCE_COMMIT = "7ca01d3821a68ced454cd1f2195be40ed697629b"
SPLITS = (range(8, 25), range(27, 39))
CAPS = {"2023-24": 2, "2024-25": 5}
CHALLENGERS = {"champion": ("recent5", 1, "hits", "top"),
               "champion_free": ("recent5", 1, "free", "top"),
               "shrink3": ("shrink3", 1, "free", "top"),
               "events_free": ("events", 1, "free", "top"),
               "hold": ("recent5", 1, "hold", "top")}


def archive_rows(path):
    raw = pd.read_csv(path)
    if raw.duplicated(["element", "fixture"]).any():
        raise ValueError("Duplicate archived player-fixture rows")
    clubs = {name: i for i, name in enumerate(sorted(raw.team.unique()), 1)}
    kickoff = pd.to_datetime(raw.kickoff_time, utc=True, format="mixed")
    first = raw.assign(kickoff=kickoff).groupby("GW").kickoff.min()
    last = raw.assign(kickoff=kickoff).groupby("GW").kickoff.max()
    players = raw[raw.position.isin({"GK", "DEF", "MID", "FWD"})].copy()
    players["kickoff"] = kickoff.loc[players.index]
    order = players.sort_values(["GW", "element", "kickoff", "fixture"])
    cols = ["total_points", "minutes", "starts", "goals_scored", "assists",
            "expected_goals", "expected_assists", "clean_sheets", "saves", "bonus",
            "yellow_cards", "red_cards"]
    sums = order.groupby(["GW", "element"])[cols].sum()
    latest = order.groupby(["GW", "element"]).tail(1).set_index(["GW", "element"])
    results = sums.join(latest[["team", "position", "value"]]).reset_index().rename(
        columns={"GW": "week", "element": "id", "team": "team_name", "position": "role",
                 "value": "price", "total_points": "points"})
    results["club"] = results.team_name.map(clubs)
    results["deadline_proxy"] = results.week.map(first) - pd.Timedelta(minutes=90)
    results["label_proxy"] = results.week.map(last) + pd.Timedelta(hours=3)
    results["appeared"] = (results.minutes > 0) | (results.yellow_cards > 0) | (results.red_cards > 0)
    return results


def forecast_frames(rows):
    results = []
    events = ["expected_goals", "expected_assists", "minutes", "starts", "clean_sheets", "saves", "bonus"]
    features = [f"lag_{field}" for field in events]
    # Training rows carry their original prior-week features. Current-week labels enter only after assembly.
    for week in range(2, 39):
        latest = rows[rows.week == week - 1]
        target_rows = rows[rows.week == week]
        if target_rows.empty or latest.empty:
            continue
        origin = target_rows.deadline_proxy.iloc[0]
        history = rows[(rows.week < week) & (rows.label_proxy < origin)]
        if history.empty:
            continue
        candidates = latest[["id", "club", "role", "price"]].copy()
        candidates = add_rates(candidates, history)
        rate = history.groupby("id", sort=False).tail(5).groupby("id")[events].mean()
        for field in events:
            candidates[f"lag_{field}"] = candidates.id.map(rate[field])
        feature_names = ["recent5", *features]
        training = pd.concat(results, ignore_index=True) if results else None
        if training is not None:
            training = training[(training.label_proxy < origin) & training.points.notna()]
        if training is not None and len(training) >= 100:
            candidates["events"] = estimator().fit(training[feature_names], training.points).predict(
                candidates[feature_names])
        else:
            candidates["events"] = candidates.recent5
        candidates["week"] = week
        candidates["label_proxy"] = target_rows.label_proxy.iloc[0]
        labels = target_rows.set_index("id")
        for label in ("points", "appeared"):
            candidates[label] = candidates.id.map(labels[label])
        results.append(candidates)
    return pd.concat(results, ignore_index=True)


def run(source, output):
    output.mkdir(parents=True, exist_ok=True)
    reports, weekly, metrics, coverage = [], [], [], {}
    with threadpool_limits(limits=2):
        for season, cap in CAPS.items():
            path = source / f"{season}.csv"
            rows = archive_rows(path)
            frame = forecast_frames(rows)
            validation, evaluation = SPLITS
            for split, weeks in (("validation", validation), ("evaluation", evaluation)):
                target = frame[frame.week.isin(weeks)].dropna(subset=["points"])
                for role, population in target.groupby("role"):
                    for model in ("recent5", "shrink3", "events"):
                        error = population[model] - population.points
                        metrics.append({"season": season, "split": split, "role": role, "model": model,
                                        "rows": len(error), "mae": error.abs().mean(),
                                        "rmse": np.sqrt(error.pow(2).mean()), "bias": error.mean()})
            decisions, initial = weekly_policies(frame, evaluation, CHALLENGERS, free_cap=cap)
            decisions["season"] = season
            weekly.append(decisions)
            table = decisions.pivot(index="week", columns="policy", values="net").dropna()
            for policy in CHALLENGERS:
                played = decisions[(decisions.policy == policy) & decisions.week.isin(table.index)]
                deltas = table[policy] - table.champion
                low, high = paired_interval(deltas.to_numpy())
                reports.append({
                    "season": season, "policy": policy, "common_weeks": len(table),
                    "net": table[policy].sum(), "delta": deltas.sum(),
                    "hits": played.hits.sum(), "gross": played.gross.sum(),
                    "transfers": played.transfers.sum(), "worst_week_delta": deltas.min(),
                    "mean_week_delta_low": low, "mean_week_delta_high": high,
                })
            coverage[season] = {"source_sha256": sha256(path.read_bytes()).hexdigest(), "transfer_cap": cap,
                                "initial_purchase_prices": initial.purchase_prices,
                                "initial_bank_tenths": initial.bank_tenths,
                                "unavailable_labels": int(frame.points.isna().sum()),
                                "common_weeks": table.index.tolist()}
    pd.DataFrame(metrics).to_csv(output / "role-errors.csv", index=False)
    pd.concat(weekly).to_csv(output / "weeks.csv", index=False)
    report = pd.DataFrame(reports)
    report.to_csv(output / "summary.csv", index=False)
    (output / "protocol.json").write_text(json.dumps({
        "source": "vaastav/Fantasy-Premier-League", "revision": SOURCE_COMMIT,
        "classification": "Exploratory retrospective comparison; no original publication timestamps",
        "cutoffs": "earliest archived kickoff −90 min; prior labels latest archived kickoff +3h",
        "candidates": "previous GW player rows with prior archived prices; four ordinary positions",
        "exclusions": "archived xP, season-end roster, AM, chips and outcomes after proxy cutoff",
        "validation_weeks": list(SPLITS[0]), "evaluation_weeks": list(SPLITS[1]),
        "seasons": coverage,
    }, indent=2) + "\n")
    print(report.to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.source, args.output)


if __name__ == "__main__":
    main()
