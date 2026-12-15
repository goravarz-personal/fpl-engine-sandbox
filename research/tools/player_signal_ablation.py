"""Evaluate isolated prior-only player signal families on common weekly squads."""

from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
import sys

import numpy as np

from fpl_engine.scoring import settle
from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty

ARMS = {"form": (0, 1), "minutes": (2, 3, 4), "form_minutes": (0, 1, 2, 3, 4),
        "events": (5, 6), "all": tuple(range(7))}


def features(history):
    groups = [group for _, group in sorted(history.items())]
    points = [sum(int(r["total_points"]) for r in group) for group in groups]
    baseline = mean(points[-5:])
    if len(groups) < 12:
        return baseline, None
    rows = [r for group in groups[-5:] for r in group]
    if any(r.get(k) in (None, "") for r in rows
           for k in ("expected_goals", "expected_assists", "starts")):
        return baseline, None
    minutes = [int(r["minutes"]) for r in rows]
    return baseline, (mean(points[-3:])-baseline, mean(points[-12:])-baseline,
                      mean(minutes), mean(int(r["starts"]) for r in rows),
                      mean(m >= 60 for m in minutes),
                      mean(float(r["expected_goals"]) for r in rows),
                      mean(float(r["expected_assists"]) for r in rows))


def train(rows):
    if len(rows) < 100:
        return {}
    x = np.array([predictors for predictors, _ in rows])
    y = np.array([residual for _, residual in rows])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    models = {}
    for name, columns in ARMS.items():
        a = (x[:, columns] - center[list(columns)]) / scale[list(columns)]
        weights = np.linalg.solve(a.T @ a + np.eye(len(columns)) * 100, a.T @ (y-y.mean()))
        models[name] = (center[list(columns)], scale[list(columns)], weights, y.mean())
    return models


def project(baseline, x, models):
    result = dict.fromkeys(("recent_five", *ARMS), baseline)
    if x is not None:
        for name, (center, scale, weights, intercept) in models.items():
            result[name] += float(intercept + ((np.array(x)[list(ARMS[name])] - center) / scale) @ weights)
    return result


def comparison(rows, models):
    training, errors, tails = defaultdict(list), defaultdict(list), defaultdict(list)
    decisions = []

    def observe(week, prior, target):
        forecasts, positions = {}, {}
        for pid, history in prior.items():
            if not history:
                continue
            baseline, x = features(history)
            position = history[max(history)][-1]["position"]
            positions[pid] = position
            forecasts[pid] = project(baseline, x, models.get(position, {}))
            if pid in target and x is not None:
                actual = sum(int(row["total_points"]) for row in target[pid])
                training[position].append((x, actual - baseline))
                if models:
                    for name, projected in forecasts[pid].items():
                        errors[name].append(projected - actual)
        if not models:
            return
        candidates = forecasts.keys() & target.keys()
        actual = {pid: sum(int(r["total_points"]) for r in target[pid]) for pid in candidates}
        for name in ("recent_five", *ARMS):
            ranked = sorted(candidates, key=lambda pid: (-forecasts[pid][name], pid))[:20]
            tails[name].append([sum(actual[pid] >= t for pid in ranked) for t in (7, 10)])
        owned = fixed_squad(prior)
        if not owned or not owned.keys() <= target.keys():
            return
        labels = {pid: outcome(pos, target[pid]) for pid, pos in owned.items()}
        scores = {}
        for name in ("recent_five", *ARMS):
            projection = {pid: forecasts[pid][name] for pid in owned}
            xi, bench, captain, vice = lineup(owned, projection)
            score = settle(xi, bench, captain, vice, labels)
            scores[name] = [score.points, score.captain_bonus]
        decisions.append({"week": week, "scores": scores})

    evaluate(rows, compare_decisions=observe)
    metrics = {}
    for name, misses in errors.items():
        scores = [w["scores"][name] for w in decisions]
        delta = [a[0]-w["scores"]["recent_five"][0] for a, w in zip(scores, decisions, strict=True)]
        metrics[name] = {"mae": mean(map(abs, misses)), "n": len(misses),
                         "rmse": mean(e*e for e in misses)**.5,
                         "top20_hits_7_10": list(map(mean, zip(*tails[name]))),
                         "net": sum(r[0] for r in scores), "captain_bonus": sum(r[1] for r in scores),
                         "paired_interval": paired_uncertainty(delta) if delta else None}
    return training, {"weeks": decisions, "metrics": metrics}


def run(root):
    earlier, report = defaultdict(list), {}
    for season, digest in sorted(DIGESTS.items()):
        models = {position: train(rows) for position, rows in earlier.items()}
        fresh, metrics = comparison(load(root / season / "merged_gw.csv", digest), models)
        report[season] = metrics | {"fit_counts": {p: len(rows) for p, rows in earlier.items()}}
        for position, rows in fresh.items():
            earlier[position].extend(rows)
    return {"classification": "Observed completed archives; earlier-season fits, no independent publication evidence",
            "fit": "Per-position residual ridge, penalty 100; 12-week support or Recent Five fallback",
            "sources": DIGESTS, "seasons": report}


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
