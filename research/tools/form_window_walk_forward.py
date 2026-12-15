"""Fit form-window mixtures on earlier seasons and score common checked-label XIs."""

import argparse
import json
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.optimize import minimize

from fpl_engine.scoring import settle
from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty

WINDOWS = (1, 3, 5, 8, 12)


def vector(history):
    form = [sum(int(row["total_points"]) for row in fixtures) for _, fixtures in sorted(history.items())]
    return tuple(mean(form[-n:]) if len(form) >= n else None for n in WINDOWS)


def fit(rows):
    if not rows:
        raise ValueError("Learn weights only from earlier eligible seasons")
    x, y = zip(*rows, strict=True)
    matrix, target = np.asarray(x), np.asarray(y)
    result = minimize(lambda w: np.mean((matrix @ w - target)**2), np.full(len(WINDOWS), .2),
                      bounds=[(0, 1)] * len(WINDOWS),
                      constraints=[{"type": "eq", "fun": lambda w: sum(w) - 1}])
    if not result.success:
        raise RuntimeError(result.message)
    return result.x.tolist()


def comparison(rows, weights):
    pool, outcomes, coverage = [], [], 0

    def observe(week, prior, target):
        nonlocal coverage
        prediction = {pid: vector(history) for pid, history in prior.items()}
        owned = fixed_squad(prior)
        for pid, projection in prediction.items():
            if None not in projection and pid in target:
                actual = sum(int(row["total_points"]) for row in target[pid])
                pool.append((projection, actual))
        if weights is None or not owned or not owned.keys() <= target.keys():
            return
        baseline, candidate = {}, {}
        actual = {pid: outcome(position, target[pid]) for pid, position in owned.items()}
        for pid in owned:
            values = prediction[pid]
            baseline[pid] = values[2] if values[2] is not None else mean(
                sum(int(row["total_points"]) for row in group)
                for _, group in sorted(prior[pid].items())[-5:]
            )
            if None not in values:
                coverage += 1
                candidate[pid] = sum(w*v for w, v in zip(weights, values, strict=True))
            else:
                candidate[pid] = baseline[pid]
        scores = {}
        for label, prediction in (("recent_five", baseline), ("learned", candidate)):
            xi, bench, captain, vice = lineup(owned, prediction)
            score = settle(xi, bench, captain, vice, actual)
            scores[label] = {"net": score.points, "captain_bonus": score.captain_bonus}
        outcomes.append({"week": week, "scores": scores})
    evaluate(rows, compare_decisions=observe)
    result = {"training_candidates": len(pool), "supported_squad_slots": coverage, "weeks": outcomes}
    if outcomes:
        totals = {label: sum(r["scores"][label]["net"] for r in outcomes) for label in ("recent_five", "learned")}
        deltas = [r["scores"]["learned"]["net"] - r["scores"]["recent_five"]["net"] for r in outcomes]
        result.update(net=totals, delta=sum(deltas), paired_block_interval=paired_uncertainty(deltas))
        result["fully_supported_forecast_mae"] = {
            "recent_five": mean(abs(x[2] - y) for x, y in pool),
            "learned": mean(abs(sum(w*v for w, v in zip(weights, x, strict=True)) - y) for x, y in pool),
        }
    return result, pool


def run(root):
    available, reports = [], {}
    for season, digest in sorted(DIGESTS.items()):
        weights = fit(available) if available else None
        report, new = comparison(load(root / season / "merged_gw.csv", digest), weights)
        reports[season] = report | {"weights": weights, "prior_training_rows": len(available)}
        available.extend(new)
    return {"classification": "Season-ordered exploratory match archives, unverified historical publication and markets",
            "source_sha256": DIGESTS, "form_windows": WINDOWS, "seasons": reports}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    print(json.dumps(run(parser.parse_args().source_root), sort_keys=True, separators=(",", ":")))
