"""Exploratory FPL component point comparison conditioned on named squads."""

from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path
from statistics import mean

from fpl_engine.event_training import fixture_event_values
from fpl_engine.forecast import before_deadline
from research.tools.commentary_exposure import load_exposure, official_events
from research.tools.commentary_goal_conversion import projections
from research.tools.historical_context_readiness import load_index
from research.tools.player_commentary_evidence import captures

ARMS = ("recent_five_named", "direct_goal_components", "shot_goal_components")
WEIGHTS_2026_27 = {
    "appearance_below_60": 1, "appearance_at_least_60": 2,
    "goal": {1: 10, 2: 6, 3: 5, 4: 4},
    "clean_sheet": {1: 4, 2: 4, 3: 1, 4: 0},
}
ROOT = Path(__file__).resolve().parents[2]
MINUTES_PRIOR = 3


def rules(season):
    if season != "2026-27":
        raise ValueError("No verified component score profile for this season")
    profile = json.loads((ROOT / "configs/official-2026-27.json").read_bytes())
    return WEIGHTS_2026_27, profile["source_evidence"]


def score_band(minutes):
    return 0 if minutes == 0 else 1 if minutes < 60 else 2


def checked_components(payload, eligible, types, weights):
    """Keep exact single-fixture scoring; omitted scoring fields stay unknown."""
    rows = {}
    for element in json.loads(payload)["elements"]:
        pid = element["id"]
        if ((eligible is not None and pid not in eligible) or pid not in types
                or len(element["explain"]) != 1):
            continue
        fixture, = element["explain"]
        raw = fixture_event_values(element, fixture, single_club_fixture=True)
        minutes, started, goals, clean = (raw.get(name) for name in ("minutes", "starts", "goals_scored", "clean_sheets"))
        if (any(type(n) is not int for n in (minutes, started, goals, clean))
                or not 0 <= minutes <= 90 or started not in (0, 1)
                or (minutes == 0 and started != 0) or goals < 0 or clean not in (0, 1)
                or (minutes == 0 and goals) or (minutes < 60 and clean)):
            continue
        total = element["stats"].get("total_points")
        type_id = types[pid]
        appearance = (0, weights["appearance_below_60"], weights["appearance_at_least_60"])[score_band(minutes)]
        component_score = {"minutes": appearance, "goals_scored": goals * weights["goal"][type_id],
                           "clean_sheets": clean * weights["clean_sheet"][type_id]}
        breakdown = {s["identifier"]: s["points"] for s in fixture["stats"]}
        if (type(total) is not int or len(breakdown) != len(fixture["stats"])
                or total != sum(breakdown.values())
                or any(breakdown.get(name, 0) != value for name, value in component_score.items())):
            continue
        key = fixture["fixture"], pid
        if key in rows:
            raise ValueError("Duplicate checked player fixture outcome")
        component = sum(component_score.values())
        rows[key] = {"minutes": minutes, "starts": started, "goals": goals, "clean": clean,
                     "points": total, "component": component, "residual": total - component,
                     "fpl_type": type_id}
    return rows


def positive_and_named_rows(exposures, lineups, codes, labels):
    """A zero-minute label needs an explicit roster identity, not just omission."""
    result = []
    positives = {row["player"]: row for row in exposures}
    anchor = exposures[0]
    for entry in lineups["players"]:
        pid = codes.get(str(entry["id"]))
        truth = labels.get((anchor["fixture"], pid))
        if truth is None:
            continue
        on_pitch = positives.get(pid)
        if on_pitch is not None:
            if (truth["minutes"] != on_pitch["minutes"] or truth["starts"] != on_pitch["starts"]
                    or not 0 <= truth["goals"] <= on_pitch["on_target"]):
                continue
            result.append(on_pitch | truth | {"shot_support": True})
        elif entry["position"] == "Substitute" and truth["minutes"] == truth["starts"] == 0:
            result.append({key: anchor[key] for key in ("week", "fixture", "club", "kickoff", "available_at")}
                          | truth | {"player": pid, "shot_support": False})
    return result


def load_named():
    weeks = range(3, 15)
    exposed, deadlines, _, evidence = load_exposure(weeks)
    _, bootstrap = load_index()
    players = defaultdict(set)
    for row in bootstrap["elements"]:
        players[str(row["code"])].add(row["id"])
    codes = {key: next(iter(ids)) for key, ids in players.items() if len(ids) == 1}
    types = {row["id"]: row["element_type"] for row in bootstrap["elements"]}
    shot_sides = defaultdict(list)
    by_club = {str(row["code"]): row["id"] for row in bootstrap["teams"]}
    for row in exposed:
        shot_sides[row["fixture"], row["club"]].append(row)
    season = "2026-27"
    weights, weight_source = rules(season)
    rows = []
    for week, (payload, _, eligible) in sorted(official_events(weeks).items()):
        labels = checked_components(payload, eligible, types, weights)
        for fixture, _, evidence_match, _ in captures(week):
            for side in ("home", "away"):
                lineup = evidence_match["lineups"][f"{side}_team"]
                verified = shot_sides[int(fixture), by_club[str(lineup["teamId"])]]
                if verified:
                    rows.extend(positive_and_named_rows(verified, lineup, codes, labels))
    if len({(row["fixture"], row["player"]) for row in rows}) != len(rows):
        raise ValueError("Duplicate named player fixture")
    return rows, deadlines, evidence, weight_source


def compare(training, player, weights):
    named_history = [row for row in training if row["player"] == player][-5:]
    if not named_history:
        return None
    role = named_history[-1]["fpl_type"]
    peers = [r for r in training if r["fpl_type"] == role and r["player"] != player]
    if not peers:
        return None
    positive = [row for row in training if row["shot_support"]]
    goal = projections(positive, player)
    recent_exposure = [r["minutes"] for r in positive if r["player"] == player][-5:]
    if goal is None or not recent_exposure:
        return None

    priors = defaultdict(list)
    recent = defaultdict(list)
    for row in named_history:
        recent[score_band(row["minutes"])].append(row)
    for row in peers:
        priors[score_band(row["minutes"])].append(row)
    missing = residual = expected_minutes = qualifying = eligible_clean = 0.0
    for band in (0, 1, 2):
        role_freq = len(priors[band]) / len(peers)
        weighted_role = MINUTES_PRIOR * role_freq
        n = len(recent[band]) + weighted_role
        if not n:
            continue
        probability = n / (len(named_history) + MINUTES_PRIOR)
        minutes = sum(r["minutes"] for r in recent[band])
        unmodelled = sum(r["residual"] for r in recent[band])
        clean = sum(r["clean"] for r in recent[band])
        if priors[band]:
            minutes += weighted_role * mean(r["minutes"] for r in priors[band])
            unmodelled += weighted_role * mean(r["residual"] for r in priors[band])
            clean += weighted_role * mean(r["clean"] for r in priors[band])
        expected_minutes += probability * minutes / n
        residual += probability * unmodelled / n
        if band == 0:
            missing = probability
        if band == 2:
            qualifying = probability
            eligible_clean = probability * clean / n

    appearance_points = ((1 - missing - qualifying) * weights["appearance_below_60"]
                         + qualifying * weights["appearance_at_least_60"])
    common = appearance_points + eligible_clean * weights["clean_sheet"][role]
    rate_scale = expected_minutes / mean(recent_exposure)
    direct = common + goal["direct_goal_rate"] * rate_scale * weights["goal"][role]
    shots = common + goal["shot_conversion"] * rate_scale * weights["goal"][role]
    return {
        "total": {"recent_five_named": mean(row["points"] for row in named_history),
                  "direct_goal_components": direct + residual, "shot_goal_components": shots + residual},
        "component": {"recent_five_named": mean(row["component"] for row in named_history),
                      "direct_goal_components": direct, "shot_goal_components": shots},
        "nonappearance_probability": missing, "clean_sheet_probability": eligible_clean,
        "expected_minutes": expected_minutes,
    }


def summarize(rows):
    if not rows:
        return {"comparisons": 0}
    return {
        "comparisons": len(rows), "actual_nonappearances": sum(y["minutes"] == 0 for y, _ in rows),
        "nonappearance_brier": mean(((y["minutes"] == 0) - p["nonappearance_probability"]) ** 2 for y, p in rows),
        "clean_sheet_brier": mean((y["clean"] - p["clean_sheet_probability"]) ** 2 for y, p in rows),
        "arms": {arm: {
            "total_points_mae": mean(abs(y["points"]-p["total"][arm]) for y, p in rows),
            "total_points_rmse": mean((y["points"]-p["total"][arm])**2 for y, p in rows)**.5,
            "component_mae": mean(abs(y["component"]-p["component"][arm]) for y, p in rows),
        } for arm in ARMS},
    }


def replay(rows, deadlines, weights, *, strict):
    ordered = sorted(rows, key=lambda r: (r["kickoff"], r["fixture"], r["player"]))
    folds, pooled = {}, []
    for week in sorted({row["week"] for row in ordered}):
        deadline = deadlines[week]
        history = [r for r in ordered if r["week"] < week and r["kickoff"] + timedelta(hours=3) < deadline
                   and (not strict or before_deadline(r["available_at"], deadline))]
        targets = [r for r in ordered if r["week"] == week]
        matched = [(y, p) for y in targets if (p := compare(history, y["player"], weights)) is not None]
        pooled.extend(matched)
        folds[week] = summarize(matched) | {"named_targets": len(targets), "training_rows": len(history)}
        for arm in ARMS:
            top = sorted(matched, key=lambda pair: (
                -pair[1]["total"][arm], pair[0]["fixture"], pair[0]["player"]
            ))[:20]
            if top:
                folds[week]["arms"][arm]["top20_seven_plus"] = sum(y["points"] >= 7 for y, _ in top)
    all_scores = summarize(pooled)
    for arm in ARMS:
        if pooled:
            all_scores["arms"][arm]["sum_weekly_top20_seven_plus"] = sum(
                fold["arms"][arm]["top20_seven_plus"] for fold in folds.values() if fold["comparisons"]
            )
    by_position = {role: summarize([(y, p) for y, p in pooled if y["fpl_type"] == role])
                   for role in sorted(weights["goal"])}
    return {"by_week": folds, "all": all_scores, "by_position": by_position,
            "nonappearance_subset": summarize([(y, p) for y, p in pooled if y["minutes"] == 0])}


def run():
    rows, deadlines, evidence, source = load_named()
    return {"classification": "Retrospective points conditional on verified named match squads; unavailable historical receipt windows",
            "rules_source": source, "season": "2026-27", "scoring_weights": WEIGHTS_2026_27,
            "position_scope": "Later retained FPL bootstrap element_type; historical contemporaneous position not established",
            "comparison_scope": "One common matched named-squad cohort for all arms, including explicitly verified zero-minute targets",
            "forecast_scope": "Named-squad conditional replay; eventual named roster not evidenced at historical deadlines",
            "source_evidence": evidence, "named_rows": len(rows),
            "explicit_zero_minute_rows": sum(r["minutes"] == 0 for r in rows),
            "named_nonappearances_with_nonzero_points": sum(r["minutes"] == 0 and r["points"] != 0 for r in rows),
            "retrospective": replay(rows, deadlines, WEIGHTS_2026_27, strict=False),
            "strict_receipts": replay(rows, deadlines, WEIGHTS_2026_27, strict=True)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
