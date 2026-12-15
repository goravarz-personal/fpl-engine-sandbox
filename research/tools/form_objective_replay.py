"""Compare prior-season forecast loss objectives on identical held-out decisions."""

import argparse
from collections import Counter
import json
from pathlib import Path

from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.component_form_replay import ADDITIONAL_2022
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty
from research.tools.position_form_attribution import armband_crossover, attribution, form_estimates
from research.tools.same_xi_captaincy import FIXED, WEIGHTS
from fpl_engine.transfers import SQUAD_COUNTS

OBJECTIVES = ("aggregate", "aggregate_mae", "selected")
POSITION_ARM = "selected_by_position"


def choose(losses):
    return min(WEIGHTS, key=lambda weight: (losses[weight], weight))


def replay(rows, previous_losses, previous_position_losses=None):
    weights = {name: choose(previous_losses[name]) for name in OBJECTIVES}
    position_weights = {role: choose((previous_position_losses or {}).get(role, Counter()))
                        for role in SQUAD_COUNTS}
    losses = {name: Counter() for name in OBJECTIVES}
    position_losses = {role: Counter() for role in SQUAD_COUNTS}
    weeks = []

    def observe(week, previous, target):
        forms = form_estimates(previous)
        projections = {
            w: {pid: terms["recent_five"] + w / FIXED * (terms["own_older"] - terms["recent_five"])
                for pid, (_, terms) in forms.items()} for w in WEIGHTS
        }
        owned = fixed_squad(previous)
        if not owned or not owned.keys() <= target.keys():
            return
        xi, _, captain, _ = lineup(owned, projections[0])
        common = {pid: outcome(forms[pid][0], target[pid]) for pid in forms.keys() & target.keys()}
        checked = {pid: common[pid] for pid in owned}
        available = {name: projections[weight] for name, weight in {"recent_five": 0, **weights}.items()}
        available[POSITION_ARM] = {pid: projections[position_weights[role]][pid]
                                   for pid, role in owned.items()}
        plans = {name: lineup(owned, forecast) for name, forecast in available.items()}
        weeks.append({"week": week,
                      "net": {name: attribution(owned, plan, checked)["net"] for name, plan in plans.items()},
                      "crossover": armband_crossover(plans, available, checked)})
        for w, forecast in projections.items():
            losses["aggregate"][w] += sum((forecast[pid] - label.points)**2 for pid, label in common.items())
            losses["aggregate_mae"][w] += sum(abs(forecast[pid] - label.points) for pid, label in common.items())
            losses["selected"][w] += sum((forecast[pid] - common[pid].points)**2 for pid in (*xi, captain))
            for pid in (*xi, captain):
                position_losses[owned[pid]][w] += (forecast[pid] - common[pid].points) ** 2

    evaluate(rows, compare_decisions=observe)
    metrics = {}
    for name in (*OBJECTIVES, POSITION_ARM):
        delta = [row["net"][name] - row["net"]["recent_five"] for row in weeks]
        effects = Counter()
        for row in weeks:
            effects.update(row["crossover"][name])
        metrics[name] = {"net_delta": sum(delta), "weekly_interval": paired_uncertainty(delta),
                         "ordered_attribution": dict(effects)}
    return {"weights": weights, "position_weights": position_weights, "metrics": metrics, "weeks": weeks}, losses | {
        "position": position_losses,
    }


def run(root, older):
    paths = {"2022-23": (older, ADDITIONAL_2022)}
    paths.update({s: (root / s / "merged_gw.csv", digest) for s, digest in DIGESTS.items()})
    losses = {name: Counter() for name in OBJECTIVES}
    position_history = {role: Counter() for role in SQUAD_COUNTS}
    seasons = {}
    for season, (path, digest) in sorted(paths.items()):
        seasons[season], observed = replay(load(path, digest), losses, position_history)
        for name in OBJECTIVES:
            losses[name].update(observed[name])
        for role in position_history:
            position_history[role].update(observed["position"][role])
    return {"classification": "Exploratory completed-match replay; markets and first publication unverified",
            "source_sha256": {s: pair[1] for s, pair in paths.items()},
            "weights": WEIGHTS, "seasons": seasons}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("season_2022", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_root, args.season_2022), sort_keys=True, separators=(",", ":")))
