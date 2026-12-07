"""Exploratory fixed-squad decision ablation for single-component form changes."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from fpl_engine.scoring import settle
from research.tools.ability_form_backtest import DIGESTS, GOAL_VALUE, download, evaluate, load, predictions
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty

ADDITIONAL_2022 = "b78a6d0456141f9033c32fc4122931baae780ac4a4938683451b1fce7a4fdd15"

METHODS = ("recent_five", "xg_only", "xa_only", "minutes_only", "combined")


def components(history):
    """Replace only the modeled contribution and preserve the remaining score."""
    _, reference = predictions(history)
    base = reference["recent_five"]
    goal = reference["older_xg_finishing_prior"] - base
    ordered = sorted(history.items())
    current = [row for _, rows in ordered[-5:] for row in rows]
    old = [row for _, rows in ordered[-12:-5] for row in rows]
    minutes = sum(float(row["minutes"]) for row in current)
    prior_minutes = sum(float(row["minutes"]) for row in old)
    assist = 0.0
    if minutes and prior_minutes and all(row.get("expected_assists") not in (None, "") for row in old):
        # The prior blends the player's older xA rate with recent credited assists.
        # This is a proxy and does not equate expected assists to FPL assists.
        observed = sum(float(row["assists"]) for row in current)
        prior = sum(float(row["expected_assists"]) for row in old) / prior_minutes
        estimated = (observed + 450 * prior) / (minutes + 450) * minutes
        assist = 3 * (estimated - observed) / len(ordered[-5:])
    usage = 0.0
    if minutes and old:
        # Forecast the next round's workload using only short-vs-recent minutes.
        # Apply to the residual after goals/assists to avoid overlapping adjustments.
        short = mean(sum(float(row["minutes"]) for row in rows) for _, rows in ordered[-2:])
        recent = minutes / len(ordered[-5:])
        residual = base - sum(
            float(row["goals_scored"]) * GOAL_VALUE[row["position"]]
            + 3 * float(row["assists"]) for row in current
        ) / len(ordered[-5:])
        usage = residual * 0.5 * (short / recent - 1)
    return dict(zip(METHODS, (base, base + goal, base + assist, base + usage,
                             base + goal + assist + usage), strict=True))


def replay(rows):
    weeks = []
    ranks = {method: Counter() for method in METHODS}

    def observe(week, previous, target):
        pool = {pid: components(history) for pid, history in previous.items()}
        owned = fixed_squad(previous)
        if not owned or not owned.keys() <= target.keys():
            return
        actual = {pid: outcome(role, target[pid]) for pid, role in owned.items()}
        observed = {pid: sum(int(row["total_points"]) for row in matches) for pid, matches in target.items()}
        choices = {}
        for method in METHODS:
            expected = {pid: value[method] for pid, value in pool.items()}
            xi, bench, captain, vice = lineup(owned, expected)
            score = settle(xi, bench, captain, vice, actual)
            choices[method] = dict(net=score.points, captain=captain, captain_bonus=score.captain_bonus,
                                   autosub=sum(actual[i].points - actual[o].points for o, i in score.substitutions))
            leaders = sorted(pool, key=lambda pid: (-expected[pid], pid))[:20]
            ranks[method].update({"labeled_top_20": sum(pid in observed for pid in leaders),
                                  "seven_plus": sum(observed.get(pid, 0) >= 7 for pid in leaders),
                                  "ten_plus": sum(observed.get(pid, 0) >= 10 for pid in leaders)})
        weeks.append({"week": week, "choices": choices})

    evaluate(rows, compare_decisions=observe)
    summary = {}
    for method in METHODS:
        deltas = [row["choices"][method]["net"] - row["choices"]["recent_five"]["net"] for row in weeks]
        totals = {key: sum(row["choices"][method][key] for row in weeks)
                  for key in ("net", "captain_bonus", "autosub")}
        summary[method] = dict(**totals, **ranks[method], delta=sum(deltas), interval=paired_uncertainty(deltas))
    return {"weeks": weeks, "summary": summary}


def run(root):
    return {"classification": "Exploratory observed seasons; common weekly redraw, unverified deadline markets",
            "sources": DIGESTS,
            "seasons": {season: replay(load(root / season / "merged_gw.csv", digest))
                        for season, digest in DIGESTS.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--additional-2022", type=Path,
                        help="evaluate only the predeclared pinned 2022/23 CSV")
    args = parser.parse_args()
    if args.additional_2022:
        result = {"classification": "Distinct exploratory component cohort; publication unverified",
                  "source": ADDITIONAL_2022, "season": "2022-23",
                  "replay": replay(load(args.additional_2022, ADDITIONAL_2022))}
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        raise SystemExit(0)
    if args.download:
        download(args.source_root)
    print(json.dumps(run(args.source_root), sort_keys=True, separators=(",", ":")))
