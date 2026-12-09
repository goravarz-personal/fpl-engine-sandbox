"""Compare direct goal rates with a two-stage shots-on-target goal model."""

from collections import defaultdict
from datetime import timedelta
import json
from statistics import mean

from fpl_engine.event_training import fixture_event_values
from fpl_engine.forecast import before_deadline
from research.tools.commentary_exposure import load_exposure, official_events, predict, score


def checked_goals(weeks):
    labels = {}
    for week, (payload, _, eligible) in official_events(weeks).items():
        for row in json.loads(payload)["elements"]:
            pid = row["id"]
            if (eligible is not None and pid not in eligible) or len(row["explain"]) != 1:
                continue
            item, = row["explain"]
            goal = fixture_event_values(row, item, single_club_fixture=True).get("goals_scored")
            points = row["stats"].get("total_points")
            if type(goal) is int and goal >= 0 and type(points) is int:
                key = week, item["fixture"], pid
                if key in labels:
                    raise ValueError("Duplicate goal label")
                labels[key] = goal, points
    return labels


def projections(training, pid):
    shots = predict(training, pid, "on_target")
    direct = predict(training, pid, "goals")
    if shots is None or direct is None:
        return None
    role, rates = shots
    earlier = [r for r in training if r["player"] == pid][-5:]
    peers = [r for r in training if r["role"] == role and r["player"] != pid]
    peer_shots = sum(r["on_target"] for r in peers)
    if not peer_shots:
        return None
    public_rate = sum(r["goals"] for r in peers) / peer_shots
    conversion = (sum(r["goals"] for r in earlier) + 30 * public_rate) / (
        sum(r["on_target"] for r in earlier) + 30
    )
    prior_minutes = mean(r["minutes"] for r in earlier) / 90
    return {"direct_goal_rate": prior_minutes * direct[1]["minute_shrinkage"],
            "shot_conversion": prior_minutes * rates["minute_shrinkage"] * conversion}



def goal_scores(rows, arms):
    metrics = score(rows, arms) if rows else {}
    for stats in metrics.values():
        stats["any_goal_brier"] = stats.pop("any_shot_brier")
    return metrics


def replay(rows, deadlines, *, strict):
    ordered = sorted(rows, key=lambda r: (r["kickoff"], r["fixture"], r["player"]))
    folds, pooled = {}, []
    arms = ("direct_goal_rate", "shot_conversion")
    for week, deadline in sorted(deadlines.items()):
        training = [r for r in ordered if r["week"] < week and r["kickoff"] + timedelta(hours=3) < deadline
                    and (not strict or before_deadline(r["available_at"], deadline))]
        targets = [r for r in ordered if r["week"] == week]
        if not targets:
            continue
        available = [(target, estimate) for target in targets
                     if (estimate := projections(training, target["player"])) is not None]
        pooled.extend((r["goals"], pred) for r, pred in available)
        folds[week] = {
            "target_appearances": len(targets), "matched_rate_comparisons": len(available),
            "top20_of_checked_appearance_cohort": {
                arm: sum(r["points"] >= 7 for r, _ in sorted(
                    available, key=lambda pair: (-pair[1][arm], pair[0]["player"]))[:20])
                for arm in arms
            },
            "scores": goal_scores([(r["goals"], pred) for r, pred in available], arms),
        }
    return {"folds": folds, "matched_rate_comparisons": len(pooled),
            "scores": goal_scores(pooled, arms)}


def run():
    weeks = range(3, 15)
    exposure, deadlines, _, receipts = load_exposure(weeks)
    labels = checked_goals(weeks)
    rows, excluded = [], defaultdict(int)
    for r in exposure:
        truth = labels.get((r["week"], r["fixture"], r["player"]))
        if truth is None or not 0 <= truth[0] <= r["on_target"]:
            excluded[r["week"]] += 1
            continue
        rows.append(r | {"goals": truth[0], "points": truth[1]})
    return {"classification": "Exploratory goal predictions conditional on checked positive appearances; no original deadline availability",
            "conversion_prior": "30 on-target shots at prior position conversion, excluding the player",
            "source_evidence": receipts, "inconsistent_or_missing_goal_labels": excluded,
            "retrospective": replay(rows, deadlines, strict=False),
            "strict_receipts": replay(rows, deadlines, strict=True)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
