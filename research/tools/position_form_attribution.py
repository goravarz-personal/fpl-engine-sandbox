"""Fixed form priors with exact retrospective decision attribution."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean

from fpl_engine.scoring import settle
from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.component_form_replay import ADDITIONAL_2022
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty

MODELS = ("recent_five", "own_older", "position_older")
PRIOR_WEIGHT = 3


def form_estimates(prior):
    """Use non-overlapping older rounds and exclude each player from their peer prior."""
    by_player, by_position = {}, defaultdict(Counter)
    for pid, history in prior.items():
        rounds = sorted(history.items())[-12:]
        _, fixtures = rounds[-1]
        role = max(fixtures, key=lambda row: row["time"])["position"]
        points = [sum(int(row["total_points"]) for row in group) for _, group in rounds]
        recent, older = points[-5:], points[:-5]
        by_player[pid] = role, recent, older
        by_position[role].update(points=sum(older), n=len(older))
    estimates = {}
    for pid, (role, recent, older) in by_player.items():
        position = by_position[role]
        peer_n = position["n"] - len(older)
        peer_mean = (position["points"] - sum(older)) / peer_n if peer_n else None
        estimates[pid] = (role, {
            "recent_five": mean(recent),
            "own_older": shrink(recent, mean(older) if older else None),
            "position_older": shrink(recent, peer_mean),
        })
    return estimates


def shrink(recent, prior_mean):
    if prior_mean is None:
        return mean(recent)
    return (sum(recent) + PRIOR_WEIGHT * prior_mean) / (len(recent) + PRIOR_WEIGHT)


def attribution(owned, plan, actual):
    xi, bench, captain, vice = plan
    score = settle(xi, bench, captain, vice, actual)
    xi_points = sum(actual[pid].points for pid in xi)
    by_role = Counter()
    for pid in score.lineup:
        by_role[owned[pid]] += actual[pid].points
    if score.bonus_player is not None:
        by_role[owned[score.bonus_player]] += score.captain_bonus
    return {"net": score.points, "xi": xi_points,
            "autosub": score.points - xi_points - score.captain_bonus,
            "captain": score.captain_bonus, "roles": dict(by_role)}



def armband_crossover(plans, projections, outcomes):
    """Cross-score each lineup with each forecast's armband ordering."""
    result = {}
    for lineup_policy, (xi, bench, _, _) in plans.items():
        for armband_policy, forecasts in projections.items():
            captain, vice = sorted(xi, key=lambda pid: (-forecasts[pid], pid))[:2]
            score = settle(xi, bench, captain, vice, outcomes)
            result[lineup_policy, armband_policy] = score.points
    baseline = result["recent_five", "recent_five"]
    return {
        name: {
            "armband_change_on_champion_xi": result["recent_five", name] - baseline,
            "xi_bench_change_with_champion_armbands": result[name, "recent_five"] - baseline,
            "lineup_armband_interaction": (result[name, name] - result[name, "recent_five"]
                                           - result["recent_five", name] + baseline),
        }
        for name in projections if name != "recent_five"
    }


def replay(rows):
    weeks, errors = [], defaultdict(lambda: defaultdict(list))

    def observe(week, previous, target):
        estimates = form_estimates(previous)
        for pid in estimates.keys() & target.keys():
            role, forecasts = estimates[pid]
            actual = outcome(role, target[pid]).points
            for name, predicted in forecasts.items():
                errors[role][name].append(predicted - actual)
        owned = fixed_squad(previous)
        if not owned or not owned.keys() <= target.keys():
            return
        checked = {pid: outcome(role, target[pid]) for pid, role in owned.items()}
        projections = {name: {pid: estimates[pid][1][name] for pid in owned} for name in MODELS}
        plans = {name: lineup(owned, expected) for name, expected in projections.items()}
        scored = {name: attribution(owned, plan, checked) for name, plan in plans.items()}
        weeks.append({"week": week, "scores": scored, "crossover": armband_crossover(
            plans, projections, checked)})

    coverage = evaluate(rows, compare_decisions=observe)["coverage"]
    scores = {}
    for name in MODELS:
        deltas = [week["scores"][name]["net"] - week["scores"]["recent_five"]["net"] for week in weeks]
        totals = {key: sum(week["scores"][name][key] for week in weeks)
                  for key in ("net", "xi", "autosub", "captain")}
        roles = Counter()
        for week in weeks:
            roles.update(week["scores"][name]["roles"])
        scores[name] = totals | {"roles": roles, "net_delta": sum(deltas),
                                 "paired_weekly_delta_interval": paired_uncertainty(deltas)}
    crossover = defaultdict(Counter)
    for week in weeks:
        for name, effects in week["crossover"].items():
            crossover[name].update(effects)
    return {"coverage": coverage, "weeks": weeks, "totals": scores, "crossover": crossover,
            "by_position": {role: {name: {"n": len(values), "mae": mean(map(abs, values)),
                                            "rmse": mean(v * v for v in values) ** .5}
                                   for name, values in sorted(group.items())}
                            for role, group in sorted(errors.items())}}


def run(root, older):
    paths = {season: (root / season / "merged_gw.csv", digest)
             for season, digest in DIGESTS.items()}
    paths["2022-23"] = older, ADDITIONAL_2022
    return {"classification": "Exploratory completed-match data; publication and markets unverified",
            "settings": {"recent_rounds": 5, "older_rounds": 7, "prior_weight": PRIOR_WEIGHT},
            "sources": {season: digest for season, (_, digest) in paths.items()},
            "seasons": {season: replay(load(path, digest)) for season, (path, digest) in paths.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("season_2022", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_root, args.season_2022), sort_keys=True, separators=(",", ":")))
