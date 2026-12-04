"""Account for the scored outfield forecast gap without refitting."""
from collections import defaultdict
import json
from math import isclose
from statistics import mean

from fpl_engine.availability import operational_availability
from fpl_engine.forecast import Forecast
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.position_event_forecasts import SCORE_COMPONENTS, run_origin

FIELDS = (*SCORE_COMPONENTS, "unmodeled_points_residual")


def component_delta(observed, projected, baseline):
    difference = {field: projected[field] - observed[field] for field in FIELDS}
    if (not isclose(sum(observed[field] for field in FIELDS), baseline, abs_tol=1e-8)
            or not isclose(sum(difference.values()), projected["total_points"] - baseline, abs_tol=1e-8)):
        raise ValueError("Component sums must reconcile on the same player and fixture")
    return difference


def run():
    report = run_origin(GW14, SHA14, score_outfield=True, diagnose_scale=True)
    snapshot, receipts = read_input_archive(GW14, SHA14)
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    mask, _, _ = operational_availability(
        tuple(Forecast(p, (report["vectors"][p.player_id]["recent_five"],)) for p in snapshot.players),
        snapshot, bootstrap, receipts["raw_bootstrap"][1].available_at, 3,
    )
    groups = defaultdict(list)
    missing = defaultdict(int)
    for item in mask:
        r = report["vectors"][item.player.player_id]
        base, = item.weekly_points
        if item.player.position == "GK":
            continue
        if "observed_form_components" not in r:
            missing["no_joined_components"] += 1
            continue
        if base is None:
            missing["masked_or_missing"] += 1
            continue
        target = [f for f in r["outfield_fixtures"] if f["week"] == snapshot.week]
        if len(target) != 1 or target[0].get("total_points") is None:
            missing["no_single_scored_fixture"] += 1
            continue
        fixture, = target
        observed = r["observed_form_usage"]
        usage = r["projected_usage"]
        delta = component_delta(r["observed_form_components"], fixture, base)
        counterfactual, = (f for f in r["observed_usage_counterfactual"] if f["week"] == snapshot.week)
        row = {"usage_fixed_total": counterfactual["total_points"], "player_id": item.player.player_id, "base": base, "outfield": fixture["total_points"],
               "deltas": delta, "past_usage": observed,
               "projected_usage": {"minutes": usage["expected_minutes"],
                                   "positive_minutes": 1-usage["probability_zero"],
                                   "sixty_minutes": usage["probability_sixty"],
                                   "start": usage["probability_start"]}}
        groups["all"].append(row)
        groups[item.player.position].append(row)
    groups["champion_top_20"] = sorted(groups["all"], key=lambda r: (-r["base"], r["player_id"]))[:20]
    def summarize(rows):
        return {"n": len(rows), "recent_five": mean(r["base"] for r in rows),
                "outfield": mean(r["outfield"] for r in rows),
                "outfield_with_observed_usage": mean(r["usage_fixed_total"] for r in rows),
                "mean_component_delta": {name: mean(r["deltas"][name] for r in rows) for name in FIELDS},
                "mean_usage_delta": {name: mean(r["projected_usage"][name] - r["past_usage"][name]
                                                for r in rows) for name in rows[0]["past_usage"]}}
    return {"classification": "Archived forecast accounting; no accuracy or calibration claim",
            "source_sha256": SHA14, "fallback_and_exclusions": dict(missing),
            "groups": {name:summarize(rows) for name, rows in groups.items()}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
