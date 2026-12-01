"""Audit next-gameweek point and event errors by role and scoring tail."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates, paired_interval, weekly_policies
from fpl_engine.research import EVENT_TARGETS, M3, dataset, estimator

TARGETS = ("minutes", *[f"actual_{event}" for event in EVENT_TARGETS])


def point_predictions(training, target):
    eligible = training[training.points.notna()]
    appearances = eligible.appeared.astype(bool)
    p = estimator().fit(eligible[M3], appearances.astype(float)).predict(target[M3]).clip(0, 1)
    scores = target[["week", "id", "role", "points"]].copy()
    scores["p_appearance"] = p
    played = eligible[appearances]
    scores["direct_points"] = estimator().fit(eligible[M3], eligible.points).predict(target[M3])
    scores["conditional_points"] = p * estimator().fit(played[M3], played.points).predict(target[M3])
    scores["recent5"] = target.recent5
    return eligible, scores


def role_predictions(training, target):
    eligible, scores = point_predictions(training, target)
    p = scores.p_appearance.to_numpy()
    outputs = []
    for feature in TARGETS:
        available = eligible[eligible[feature].notna()]
        playing = available[available.appeared.astype(bool)]
        # Preserve minute-less card events for points. Event targets here are nonnegative.
        pooled = estimator().fit(available[M3], available[feature]).predict(target[M3]).clip(0)
        conditional = np.zeros(len(target))
        prior = np.zeros(len(target))
        for role in target.role.unique():
            mask = (target.role == role).to_numpy()
            local = available[available.role == role]
            local_playing = playing[playing.role == role]
            if len(local_playing) >= 40:
                model = estimator().fit(local_playing[M3], local_playing[feature])
                conditional[mask] = p[mask] * model.predict(target.loc[mask, M3]).clip(0)
            elif len(local):
                conditional[mask] = local[feature].mean()
            prior[mask] = local[feature].mean() if len(local) else available[feature].mean()
        for name, estimate in (("position_prior", prior), ("direct_pooled", pooled),
                               ("minutes_conditioned_role", conditional)):
            outputs.append(pd.DataFrame({
                "week": target.week.to_numpy(), "role": target.role.to_numpy(),
                "actual": target[feature].to_numpy(), "predicted": estimate,
                "target": feature.removeprefix("actual_"), "model": name,
            }))
    for model in ("direct_points", "conditional_points", "recent5"):
        outputs.append(pd.DataFrame({
            "week": scores.week, "role": scores.role, "actual": scores.points,
            "predicted": scores[model], "target": "points", "model": model,
        }))
    return pd.concat(outputs, ignore_index=True), scores


def error_metrics(data):
    work = data.dropna(subset=["actual", "predicted"]).copy()
    work["abs_error"] = (work.predicted - work.actual).abs()
    work["squared_error"] = work.abs_error ** 2
    work["bias"] = work.predicted - work.actual
    return work.groupby(["season", "split", "role", "target", "model"]).agg(
        rows=("actual", "size"), mean_actual=("actual", "mean"),
        mean_prediction=("predicted", "mean"), mae=("abs_error", "mean"),
        mse=("squared_error", "mean"), bias=("bias", "mean"),
    ).reset_index().assign(rmse=lambda df: np.sqrt(df.mse))


def top_tail(scores, split):
    reports = []
    for model in ("recent5", "direct_points", "conditional_points"):
        for (week, role), group in scores.groupby(["week", "role"]):
            scored = group.dropna(subset=["points", model])
            if scored.empty:
                continue
            count = max(1, len(scored) // 10)
            high = scored.sort_values([model, "id"], ascending=[False, True]).head(count)
            oracle = scored.sort_values(["points", "id"], ascending=[False, True]).head(count)
            reports.append({
                "split": split, "week": week, "role": role, "model": model, "selected": len(high),
                "predicted_top_mean": high[model].mean(), "realized_top_mean": high.points.mean(),
                "top_mean_bias": (high[model] - high.points).mean(),
                "top_overlap": len(set(high.id) & set(oracle.id)),
                "captain_candidate_points": high.points.iloc[0],
            })
    return reports


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    forecasts, high, errors = [], [], []
    with threadpool_limits(limits=2):
        source = dataset(root)
        for season, (validation, evaluation) in SPLITS.items():
            # No live tuning. Fit every origin independently; previously seen evaluation
            # weeks remain exploratory. Use only a fixed three-week validation audit.
            weeks = tuple(validation)[-3:] + tuple(evaluation)
            for week in weeks:
                target = source[(source.season == season) & (source.week == week)].copy()
                if target.empty:
                    continue
                origin = target.deadline.iloc[0]
                training = source[(source.deadline < origin) & (source.label_proxy < origin)
                                  & source.points.notna()]
                old = training[training.season == season]
                add_rates(target, old if not old.empty else training.assign(id=-1))
                detail, scores = role_predictions(training, target)
                split = "validation" if week in validation else "evaluation"
                forecasts.append(detail.assign(season=season, split=split))
                high.extend({"season": season, **row} for row in top_tail(scores, split))
                for model in ("recent5", "direct_points", "conditional_points"):
                    cuts = pd.cut(scores.points, [-np.inf, 2, 6, np.inf],
                                  labels=["0–2 or negative", "3–6", "7+"])
                    for band, chunk in scores.groupby(cuts, observed=True):
                        delta = chunk[model] - chunk.points
                        errors.append({"season": season, "split": split, "week": week, "model": model,
                                       "actual_band": band, "rows": len(chunk), "abs_sum": delta.abs().sum(),
                                       "squared_sum": delta.pow(2).sum(), "signed_sum": delta.sum()})
    metrics = error_metrics(pd.concat(forecasts, ignore_index=True))
    metrics.to_csv(output / "role-errors.csv", index=False)
    pd.DataFrame(high).to_csv(output / "predicted-top-decile.csv", index=False)
    pd.DataFrame(errors).to_csv(output / "actual-band-sums.csv", index=False)
    print(metrics[(metrics.split == "evaluation") & (metrics.target.isin(["points", "minutes"]))]
          [["season", "role", "target", "model", "rows", "mae", "rmse"]].to_string(index=False))



def decisions(root, output):
    output.mkdir(parents=True, exist_ok=True)
    details, results = [], []
    policies = {
        "champion_free": ("recent5", 1, "free", "top"),
        "pooled_free": ("direct_points", 1, "free", "top"),
        "conditioned_free": ("conditional_points", 1, "free", "top"),
        "conditioned_minutes_aware_captain": ("conditional_points", 1, "free", "appearance_aware"),
    }
    with threadpool_limits(limits=2):
        source = dataset(root)
        for season, (_, evaluation) in SPLITS.items():
            projected = []
            for week in evaluation:
                target = source[(source.season == season) & (source.week == week)].copy()
                if target.empty:
                    continue
                origin = target.deadline.iloc[0]
                prior = source[(source.deadline < origin) & (source.label_proxy < origin)
                               & source.points.notna()]
                history = prior[prior.season == season]
                add_rates(target, history if not history.empty else prior.assign(id=-1))
                _, scores = point_predictions(prior, target)
                for field in ("direct_points", "conditional_points"):
                    target[field] = scores[field]
                target["p_appear"] = scores.p_appearance
                projected.append(target)
            frame = pd.concat(projected, ignore_index=True)
            weekly, _ = weekly_policies(frame, evaluation, policies, free_cap=5)
            weekly["season"] = season
            details.append(weekly)
            baseline = weekly[weekly.policy == "champion_free"].set_index("week").net
            for name, group in weekly.groupby("policy"):
                pair = pd.concat({"net": group.set_index("week").net, "baseline": baseline}, axis=1).dropna()
                delta = pair.net - pair.baseline
                low, high = paired_interval(delta.to_numpy())
                scored = group[group.week.isin(pair.index)]
                results.append({"season": season, "policy": name, "weeks": len(pair),
                                "net": pair.net.sum(), "delta": delta.sum(),
                                "captain_bonus": scored.captain_bonus.sum(),
                                "transfers": scored.transfers.sum(), "hits": scored.hits.sum(),
                                "weekly_delta_low": low, "weekly_delta_high": high})
    pd.concat(details, ignore_index=True).to_csv(output / "weeks.csv", index=False)
    table = pd.DataFrame(results)
    table.to_csv(output / "summary.csv", index=False)
    print(table.to_string(index=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--decisions", action="store_true")
    args = parser.parse_args()
    (decisions if args.decisions else run)(args.data, args.output)


if __name__ == "__main__":
    main()
