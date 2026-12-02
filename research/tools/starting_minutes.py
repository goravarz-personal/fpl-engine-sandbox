"""Chronological exploratory starts/minutes and points-ranking comparison."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge

from fpl_engine.event_training import fixture_event_values

ARCHIVE = Path("experiments/prospective/2026-27-gw14")


def rows():
    with ZipFile(ARCHIVE / "captures.zip") as archive:
        manifest = json.loads(archive.read("manifest.json"))

        def read(key):
            data = archive.read(key + ".json")
            if sha256(data).hexdigest() != manifest[key]["sha256"]:
                raise ValueError(f"Receipt mismatch: {key}")
            return json.loads(data)

        clubs = {p["id"]: p["team"] for p in read("raw_bootstrap")["elements"]}
        fixtures = {f["id"]: f for f in read("raw_fixtures")}
        for week in range(9, 13):
            event = read(f"raw_event_{week}")
            count = Counter(c for f in fixtures.values() if f["event"] == week for c in (f["team_h"], f["team_a"]))
            for p in event["elements"]:
                for e in p["explain"]:
                    f = fixtures[e["fixture"]]
                    club = clubs.get(p["id"])
                    if f["event"] != week or club not in (f["team_h"], f["team_a"]):
                        continue
                    targets = fixture_event_values(p, e, single_club_fixture=count[club] == 1)
                    if targets.get("starts") in (0, 1) and targets.get("minutes") is not None:
                        yield week, p["id"], targets["starts"], targets["minutes"], sum(x["points"] for x in e["stats"])


def origin_features(data, week):
    history = {}
    for old, player, start, minutes, points in sorted(data):
        if old < week:
            history.setdefault(player, []).append((start, minutes, points))
    result = []
    for origin, player, start, minutes, points in data:
        if origin != week or player not in history:
            continue
        sample = np.array(history[player][-3:])
        averages = sample.mean(axis=0)
        previous = sample[-1]
        features = [averages[0], averages[1] / 90, previous[0], previous[1] / 90]
        rate = sample[:, 2].sum() / max(1, sample[:, 1].sum())
        result.append((player, start, minutes, points, features, averages[2], rate))
    return result


def evaluate(data, week):
    train = [row for origin in range(10, week) for row in origin_features(data, origin)]
    test = origin_features(data, week)
    x = [r[4] for r in train]
    target_x = [r[4] for r in test]
    starts = np.array([r[1] for r in test])
    minutes = np.array([r[2] for r in test])
    ids, actual = [r[0] for r in test], [r[3] for r in test]
    predicted = {
        "population": (np.full(len(test), np.mean([r[1] for r in train])),
                       np.full(len(test), np.mean([r[2] for r in train]))),
        "recent": (np.array(target_x)[:, 0], np.array(target_x)[:, 1] * 90),
        "regularized": (LogisticRegression().fit(x, [r[1] for r in train]).predict_proba(target_x)[:, 1],
                        np.clip(Ridge().fit(x, [r[2] for r in train]).predict(target_x), 0, 90)),
    }

    def selection(values):
        picked = sorted(range(len(test)), key=lambda i: (-values[i], ids[i]))[:11]
        return {"gross_player_points": sum(actual[i] for i in picked), "ids": [ids[i] for i in picked]}

    metrics = {}
    for key, (probability, expected) in predicted.items():
        bands = []
        for lower in (0, .2, .4, .6, .8):
            upper = lower + .2
            mask = (probability >= lower) & ((probability < upper) | ((upper == 1) & (probability == 1)))
            if mask.any():
                bands.append([lower, int(mask.sum()), float(probability[mask].mean()), float(starts[mask].mean())])
        metrics[key] = {"start_brier": float(np.mean((probability - starts) ** 2)),
                        "minutes_mae": float(np.mean(np.abs(expected - minutes))),
                        "minutes_rmse": float(np.sqrt(np.mean((expected - minutes) ** 2))),
                        "calibration": bands}
    return {"week": week, "training_rows": len(train), "common_rows": len(test), "metrics": metrics,
            "unconstrained_top_11": {
                "recent_points": selection([r[5] for r in test]),
                "estimated_minutes_times_prior_points_rate": selection(predicted["regularized"][1] * [r[6] for r in test]),
            }}


if __name__ == "__main__":
    data = list(rows())
    print(json.dumps({"classification": "Exploratory later-receipt replay; no verified historical predictor snapshot",
                      "official_labels": len(data), "evaluation": [evaluate(data, week) for week in (11, 12)]}, indent=2))
