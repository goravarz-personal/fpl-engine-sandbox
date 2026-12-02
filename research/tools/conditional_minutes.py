"""Fixed chronological exploratory replay, disjoint from the 2026/27 E25 weeks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import SOURCE_COMMIT, archive_rows
from fpl_engine.forecast import Forecast, Player
from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import draft_squad, optimize


def historical(rows, origin):
    return rows[(rows.week < origin.week) & (rows.label_proxy < origin.deadline_proxy)]


def replay(rows):
    rows = rows[(rows.minutes <= 90) & rows.starts.isin([0, 1])]
    weeks = range(8, 13)
    reports = []
    for week in weeks:
        test = rows[rows.week == week].set_index("id", drop=False)
        earlier = historical(rows, test.iloc[0])
        by_player = {player: frame for player, frame in earlier.groupby("id")}
        prior = counts(zip(earlier.starts, earlier.minutes))
        previous = earlier[earlier.week == week - 1]
        # Eligibility, price, role and club originate in the previous archived round.
        candidates = previous[previous.id.isin(by_player)].set_index("id", drop=False)
        models = {key: {} for key in ("three", "five", "conditional", "regularized")}
        training = []
        for training_week in range(3, week):
            for row in earlier[earlier.week == training_week].itertuples():
                past = by_player[row.id]
                past = past[(past.week < training_week) & (past.label_proxy < row.deadline_proxy)].tail(3)
                if len(past):
                    training.append((features(past), row.starts, row.minutes))
        x, starts, minutes = zip(*training)
        classifiers = [LogisticRegression().fit(x, y) for y in (
            starts, np.asarray(minutes) >= 60, np.asarray(minutes) == 0,
        )]
        ridge = Ridge().fit(x, minutes)
        target = []
        for player in candidates.index:
            history = by_player[player]
            for key, width, strength in (("three", 3, 0), ("five", 5, 0), ("conditional", 5, 3)):
                past = history.tail(width)
                estimate = minutes_forecast(zip(past.starts, past.minutes), prior=prior, prior_weight=strength)
                models[key][player] = (estimate.probability_start, estimate.probability_sixty,
                                      estimate.probability_zero, estimate.expected_minutes)
            target.append(features(history.tail(3)))
        predictions = np.column_stack([*(c.predict_proba(target)[:, 1] for c in classifiers),
                                       np.clip(ridge.predict(target), 0, 90)])
        models["regularized"] = dict(zip(candidates.index, predictions))
        actual = [p for p in candidates.index if p in test.index]
        labels = test.loc[actual]
        metrics = {key: scores(np.asarray([model[p] for p in actual]), labels)
                   for key, model in models.items()}
        recent = {p: by_player[p].points.tail(5).mean() for p in candidates.index}
        rates = {p: by_player[p].points.tail(5).sum() / max(1, by_player[p].minutes.tail(5).sum())
                 for p in candidates.index}
        scores_by_policy = {"recent_points": recent, **{
            key: {p: value[3] * rates[p] for p, value in values.items()} for key, values in models.items()
        }}
        assessments = decisions(candidates, test, scores_by_policy)
        reports.append({"week": week, "covered": len(actual), "metrics": metrics, "decision": assessments})
    return reports


def features(frame):
    last = frame.iloc[-1]
    return [frame.starts.mean(), frame.minutes.mean() / 90, last.starts, last.minutes / 90]


def scores(prediction, actual):
    start, sixty, zero, minutes = prediction.T
    targets = (actual.starts, actual.minutes >= 60, actual.minutes == 0)
    result = {name: float(np.mean((p - y) ** 2)) for name, p, y in
              zip(("start_brier", "sixty_brier", "zero_brier"), (start, sixty, zero), targets)}
    result.update(minutes_mae=float(np.mean(abs(minutes - actual.minutes))),
                  minutes_rmse=float(np.sqrt(np.mean((minutes - actual.minutes) ** 2))),
                  sixty_accuracy=float(np.mean((sixty >= .5) == targets[1])))
    # Realized branches are diagnostic strata only, never training inputs at this origin.
    error = minutes - actual.minutes
    branches = {"starter": actual.starts == 1,
                "substitute": (actual.starts == 0) & (actual.minutes > 0),
                "unused": (actual.starts == 0) & (actual.minutes == 0)}
    result["minutes_by_realized_branch"] = {
        key: {"rows": int(mask.sum()), "mae": float(np.mean(np.abs(error[mask]))),
              "signed_error": float(np.mean(error[mask]))}
        for key, mask in branches.items() if mask.any()
    }
    result["calibration"] = {}
    for name, p, y in zip(("start", "sixty", "zero"), (start, sixty, zero), targets):
        bins = np.minimum(4, (p * 5).astype(int))
        result["calibration"][name] = [
            [i, int(mask.sum()), float(p[mask].mean()), float(y[mask].mean())]
            for i in range(5) if (mask := bins == i).any()
        ]
    return result


def decisions(candidates, labels, policies):
    players = [Player(p.id, p.club, p.role, p.price) for p in candidates.itertuples()]

    def forecasts(points):
        return tuple(Forecast(p, (points[p.player_id],)) for p in players)

    initial = draft_squad(forecasts(policies["recent_points"]), 1000)
    assessments = {}
    for name, points in policies.items():
        choice = optimize(forecasts(points), initial, 1, max_transfers=1)
        squad = set(dict(choice.state.purchase_prices))
        if not squad <= set(labels.index):
            return {"status": "missing_realized_squad_labels"}
        starters = choice.weekly_lineups[0]
        bench = tuple(sorted(squad - set(starters), key=lambda p: (-points[p], p)))
        captain, vice = sorted(starters, key=lambda p: (-points[p], p))[:2]
        outcomes = {p: Outcome(candidates.loc[p, "role"], int(labels.loc[p, "points"]),
                               bool(labels.loc[p, "appeared"])) for p in squad}
        score = settle(starters, bench, captain, vice, outcomes, hit_points=choice.hit_points)
        assessments[name] = {"net": score.points, "hits": choice.hit_points,
                             "captain_bonus": score.captain_bonus, "incoming": choice.incoming}
    return assessments


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps({"classification": "Retrospective timing proxy; weekly reset to common hypothetical state",
                          "source_revision": SOURCE_COMMIT, "sha256": sha256(args.csv.read_bytes()).hexdigest(),
                          "weeks": replay(archive_rows(args.csv))}, indent=2))
