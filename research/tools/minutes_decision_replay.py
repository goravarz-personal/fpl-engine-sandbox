"""Earlier-season minutes and same-squad decision sensitivity."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean

from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.scoring import settle
from research.tools.ability_form_backtest import DIGESTS, download, evaluate, load, predictions
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty

ORIGINS = frozenset(range(7, 13))


def estimate(recent, older, position_prior):
    short = minutes_forecast(recent, prior=position_prior, prior_weight=3)
    player_prior = counts(older) + 3 * position_prior / position_prior.sum()
    long = minutes_forecast(recent, prior=player_prior, prior_weight=5)
    return short, long


def run_season(rows):
    by_model = defaultdict(list)
    forecast_errors = defaultdict(lambda: defaultdict(list))
    points = defaultdict(list)
    skipped = Counter()
    labels = ("recent_five", "ewma", "short_usage", "long_usage")

    def compare(week, previous, target):
        position_rows = defaultdict(list)
        timelines = {}
        for pid, weeks in previous.items():
            played = sorted((r for matches in weeks.values() for r in matches), key=lambda r: r["time"])
            latest = played[-1]
            same_role = [r for r in played if (r["team"], r["position"]) == (latest["team"], latest["position"])]
            timelines[pid] = latest["position"], same_role
            position_rows[latest["position"]].extend((int(r["starts"]), int(r["minutes"])) for r in same_role)
        priors = {role: counts(labels) for role, labels in position_rows.items()}
        forecasts = {k: {} for k in labels}
        for pid, (role, timeline) in timelines.items():
            used = [(int(r["starts"]), int(r["minutes"])) for r in timeline]
            short, long = estimate(used[-3:], used[-10:-3], priors[role])
            role_only = minutes_forecast((), prior=priors[role], prior_weight=1)
            base = predictions(previous[pid])[1]
            regular = base["recent_five"]
            last_five = timeline[-5:]
            minutes_total = sum(int(r["minutes"]) for r in last_five)
            rate = sum(int(r["total_points"]) for r in last_five) / minutes_total if minutes_total else None
            forecasts["recent_five"][pid] = regular
            forecasts["ewma"][pid] = base["ewma_half_life_four"]
            for key, usage in (("short_usage", short), ("long_usage", long)):
                forecasts[key][pid] = .8 * regular + .2 * usage.expected_minutes * rate if rate is not None else regular

            actual = target.get(pid, ())
            if len(actual) != 1 or (actual[0]["team"], actual[0]["position"]) != (timeline[-1]["team"], role):
                continue
            actual, = actual
            minutes, started, score = map(int, (actual["minutes"], actual["starts"], actual["total_points"]))
            for name, forecast in (("position_prior", role_only), ("recent_three", short), ("longer_role", long)):
                by_model[name].append((forecast.expected_minutes-minutes,
                                       (forecast.probability_start-started)**2,
                                       (forecast.probability_sixty-(minutes >= 60))**2,
                                       ((1-forecast.probability_zero)-(minutes > 0))**2))
            for key in labels:
                for cohort, include in (("all", True), ("started", started), ("60_plus", minutes >= 60),
                                        ("7_plus_points", score >= 7)):
                    if include:
                        forecast_errors[key][cohort].append(forecasts[key][pid] - score)

        owned = fixed_squad(previous)
        if not owned or any(len(target.get(pid, ())) != 1 or target[pid][0]["team"] != timelines[pid][1][-1]["team"]
                            for pid in owned):
            skipped["incomplete_or_changed_owned_fixture"] += 1
            return
        actual = {pid: outcome(role, target[pid]) for pid, role in owned.items()}
        for key in labels:
            xi, bench, captain, vice = lineup(owned, forecasts[key])
            score = settle(xi, bench, captain, vice, actual)
            points[key].append({"week": week, "points": score.points, "captain": captain, "vice": vice,
                                "xi": xi, "bench": bench, "captain_points": score.captain_bonus,
                                "autosub_points": sum(actual[i].points - actual[o].points
                                                      for o, i in score.substitutions)})

    evaluate(rows, compare_decisions=compare, origin_weeks=ORIGINS)
    return {"skipped": dict(skipped), "usage_accuracy": {
                k: {"rows": len(v), "minutes_mae": mean(abs(a) for a, *_ in v),
                    "starts_brier": mean(b for _, b, _, _ in v),
                    "sixty_brier": mean(c for _, _, c, _ in v),
                    "appearance_brier": mean(d for _, _, _, d in v)} for k, v in by_model.items()},
            "points_accuracy": {k: {group: {"n": len(v), "mae": mean(map(abs, v)), "bias": mean(v)}
                                    for group, v in groups.items()} for k, groups in forecast_errors.items()},
            "score_totals": {k: sum(r["points"] for r in values) for k, values in points.items()},
            "paired_interval": {k: paired_uncertainty([b["points"]-a["points"] for a, b in
                                                    zip(points["recent_five"], values)])
                                for k, values in points.items() if k != "recent_five"},
            "per_origin": dict(points)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.sources)
    print(json.dumps({"classification": "Exploratory earlier rounds; no historical market or deadline verification",
                      "origin_window": sorted(ORIGINS),
                      "seasons": {season: run_season(load(args.sources / season / "merged_gw.csv", digest))
                                  for season, digest in DIGESTS.items()}}, sort_keys=True, separators=(",", ":")))
