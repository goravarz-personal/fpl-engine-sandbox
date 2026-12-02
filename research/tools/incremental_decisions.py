"""Execute fixed incremental usage and midfielder opponent hypotheses."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import SOURCE_COMMIT, archive_rows
from research.tools.conditional_minutes import decisions, features, historical


class InsufficientUsageLabels(ValueError):
    pass


def midfielder_ratios(past):
    rates = past[past.position == "MID"].copy()
    rates["involvement"] = rates.goals_scored + rates.assists
    league = rates.involvement.mean()
    fixture = rates.groupby(["opponent_team", "was_home", "fixture"]).involvement.mean()
    groups = fixture.groupby(level=[0, 1]).agg(["sum", "size"])
    return ((groups["sum"] + 10 * league) / ((groups["size"] + 10) * league)).clip(
        .85, 1.15).where(groups["size"] >= 5, 1)


def evaluate(summary, raw, week, *, decision_rule=decisions, candidate_rule=None, prediction_origin=None):
    actual = summary[summary.week == week].set_index("id")
    earlier = historical(summary, actual.iloc[0])
    if prediction_origin is not None:
        earlier = earlier[earlier.label_proxy < prediction_origin]
    candidates = earlier[earlier.week == week - 1]
    if candidate_rule is not None:
        candidates = candidate_rule(candidates, earlier, week)
    candidates = candidates.set_index("id", drop=False)
    groups = dict(tuple(earlier.groupby("id")))
    training = []
    for origin in range(3, week):
        for row in earlier[earlier.week == origin].itertuples():
            history = groups[row.id]
            history = history[(history.week < origin) & (history.label_proxy < row.deadline_proxy)].tail(3)
            if len(history):
                training.append((features(history), row.starts > 0))
    if not training or len({start for _, start in training}) != 2:
        raise InsufficientUsageLabels("Prior archive has no usable mix of verified start labels")
    x, starts = zip(*training)
    recent_x = [features(groups[p].tail(3)) for p in candidates.index]
    start_probability = LogisticRegression().fit(x, starts).predict_proba(recent_x)[:, 1]
    branch = earlier.assign(started=earlier.starts > 0).groupby(["role", "started"]).minutes.mean()
    recent, combined = {}, {}
    for p, probability in zip(candidates.itertuples(), start_probability):
        past = groups[p.id]
        five = past.tail(5)
        recent[p.id] = five.points.mean()
        rate = five.points.sum() / max(1, five.minutes.sum())
        modeled = probability * branch[p.role, True] + (1 - probability) * branch[p.role, False]
        minutes = (.5 * past.minutes.tail(3).mean() + .5 * modeled)
        combined[p.id] = .8 * recent[p.id] + .2 * minutes * rate
    known_weeks = set(earlier.week)
    ratios = midfielder_ratios(raw[raw.GW.isin(known_weeks)])
    scenario = raw[raw.GW == week].drop_duplicates(["team", "fixture"])
    schedule = {}
    for club, matches in scenario.groupby("team"):
        if len(matches) == 1:
            item = matches.iloc[0]
            schedule[club] = item.opponent_team, item.was_home
    midfield = {
        p.id: recent[p.id] * (ratios.get(schedule.get(p.team_name), 1) if p.role == "MID" else 1)
        for p in candidates.itertuples()
    }
    policies = {"recent_five": recent, "usage_blend": combined, "midfield_opponent": midfield}
    covered = sorted(set(candidates.index) & set(actual.index))
    metrics = {}
    for name, prediction in policies.items():
        rated = pd.Series({p: prediction[p] for p in covered})
        residual = rated - actual.loc[covered, "points"]
        top = sorted(covered, key=lambda p: (-prediction[p], p))[:25]
        metrics[name] = {"mae": float(abs(residual).mean()), "rmse": float(np.sqrt((residual ** 2).mean())),
                         "mean_error": float(residual.mean()),
                         "high_return_top_25": int((actual.loc[top, "points"] >= 7).sum())}
    settlement = decision_rule(candidates, actual, dict(policies, recent_points=recent))
    settlement.pop("recent_points", None)
    return {"week": week, "covered": len(covered), "metrics": metrics, "decision": settlement}


def run(path):
    raw = pd.read_csv(path)
    raw = raw[raw.position.isin(("GK", "DEF", "MID", "FWD"))]
    with threadpool_limits(limits=1):
        rows = archive_rows(path)
        return {"classification": "Exploratory weekly-reset decision replay and final calendar scenario",
                "source_revision": SOURCE_COMMIT, "sha256": sha256(path.read_bytes()).hexdigest(),
                "weeks": [evaluate(rows, raw, week) for week in range(13, 18)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    print(json.dumps(run(parser.parse_args().csv), indent=2))
