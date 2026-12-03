"""Common fixed-squad exploratory decisions using completed-match data only."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
from random import Random
from statistics import mean

from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import SQUAD_COUNTS
from research.tools.ability_form_backtest import DIGESTS, download, evaluate, load, predictions

METHODS = ("recent_five", "ewma_half_life_four")
FORMATIONS = [(1, d, m, 10-d-m) for d, m in product(range(3, 6), range(2, 6)) if 1 <= 10-d-m <= 3]


def fixed_squad(histories):
    """Use only prior minutes and role/team records to select the common squad."""
    candidates = []
    for pid, rounds in histories.items():
        rows = sorted(rounds.items())
        recent = [r for _, week in rows[-5:] for r in week]
        last = max(recent, key=lambda row: row["time"])
        candidates.append((sum(int(r["minutes"]) for r in recent), pid,
                           last["position"], last["team"]))
    positions, clubs, owned = Counter(), Counter(), {}
    for _, pid, role, club in sorted(candidates, key=lambda row: (-row[0], row[1])):
        if club and positions[role] < SQUAD_COUNTS[role] and clubs[club] < 3:
            owned[pid] = role
            positions[role] += 1
            clubs[club] += 1
    return owned if positions == SQUAD_COUNTS else {}


def lineup(owned, expected):
    by_position = {role: sorted((p for p in owned if owned[p] == role),
                                key=lambda p: (-expected[p], p)) for role in SQUAD_COUNTS}
    options = [tuple(p for role, n in zip(SQUAD_COUNTS, form) for p in by_position[role][:n])
               for form in FORMATIONS]
    xi = max(options, key=lambda choice: sum(expected[p] for p in choice) +
             max(expected[p] for p in choice))
    captain, vice = sorted(xi, key=lambda p: (-expected[p], p))[:2]
    bench = tuple(sorted(owned.keys() - set(xi),
                         key=lambda p: (owned[p] != "GK", -expected[p], p)))
    return xi, bench, captain, vice


def outcome(role, matches):
    return Outcome(role, sum(int(r["total_points"]) for r in matches),
                   any(int(r[field]) > 0 for r in matches for field in
                       ("minutes", "red_cards", "yellow_cards")))


def plan_origin(previous):
    """Build one common squad and both policies without reading target rows."""
    before = {pid: predictions(hist)[1] for pid, hist in previous.items()}
    owned = fixed_squad(previous)
    choices = {
        method: lineup(owned, {p: before[p][method] for p in owned})
        for method in METHODS
    } if owned else {}
    return owned, before, choices


def paired_uncertainty(deltas, *, seed=42, draws=2000):
    """Circular four-origin bootstrap for a descriptive within-season interval."""
    if not deltas:
        return None
    rng = Random(seed)
    n = len(deltas)
    bootstrap = []
    for _ in range(draws):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(deltas[(start + i) % n] for i in range(4))
        bootstrap.append(mean(sample[:n]))
    ordered = sorted(bootstrap)
    return [ordered[int(draws * .025)], ordered[int(draws * .975) - 1]]


def evaluate_decisions(rows):
    logs, skipped = [], Counter()
    rank = {method: [] for method in METHODS}
    accuracy = {method: {} for method in METHODS}
    keeper = Counter()
    roles = ("GK", "DEF", "MID", "FWD")

    def compare(week, previous, target):
        owned, before, choices = plan_origin(previous)
        for pid, forecast in before.items():
            if pid not in target:
                continue
            matches = target[pid]
            points = sum(int(row["total_points"]) for row in matches)
            minutes = sum(int(row["minutes"]) for row in matches)
            slices = ["all"]
            if not minutes:
                slices.append("zero_minutes")
            if any(int(row["starts"]) > 0 for row in matches):
                slices.append("started")
            if minutes >= 60:
                slices.append("minutes_60_plus")
            if points >= 7:
                slices.append("points_7_plus")
            for method in METHODS:
                error = forecast[method] - points
                for key in slices:
                    stats = accuracy[method].setdefault(key, [0, 0., 0., 0.])
                    stats[0] += 1
                    stats[1] += abs(error)
                    stats[2] += error**2
                    stats[3] += error

        if not owned or not owned.keys() <= target.keys():
            skipped["missing_owned_outcomes_or_squad"] += 1
            return
        actual = {pid: outcome(role, target[pid]) for pid, role in owned.items()}
        keepers = [pid for pid, role in owned.items() if role == "GK"]
        fixed_starter = keepers[0]  # Prior minutes order from the common squad.
        recent_starter = next(pid for pid in choices["recent_five"][0] if owned[pid] == "GK")
        for name, player in (("fixed_minutes", fixed_starter), ("recent_five", recent_starter)):
            backup = next(pid for pid in keepers if pid != player)
            scorer = actual[player] if actual[player].appeared else actual[backup]
            keeper[name + "_points"] += scorer.points
            keeper[name + "_fallbacks"] += not actual[player].appeared and actual[backup].appeared
        keeper["starter_disagreements"] += fixed_starter != recent_starter

        decisions = {}
        for method in METHODS:
            expected = {pid: values[method] for pid, values in before.items()}
            xi, bench, captain, vice = choices[method]
            score = settle(xi, bench, captain, vice, actual)
            pool = sorted(before, key=lambda p: (-expected[p], p))[:20]
            observed = [sum(int(r["total_points"]) for r in target[p]) for p in pool if p in target]
            rank[method].append((sum(x >= 7 for x in observed), sum(x >= 10 for x in observed),
                                 len(observed)))
            decisions[method] = {"points": score.points, "captain": captain, "vice": vice,
                                 "xi": xi, "bench": bench, "bonus_points": score.captain_bonus,
                                 "starting_xi_points": sum(actual[p].points for p in xi),
                                 "formation": [sum(owned[p] == role for p in xi) for role in roles],
                                 "autosub_points": sum(actual[i].points - actual[o].points
                                                       for o, i in score.substitutions),
                                 "autosubs": score.substitutions,
                                 "vice_used": score.bonus_player == vice}
        logs.append({"week": week, "decisions": decisions})

    evaluate(rows, compare_decisions=compare)
    deltas = [row["decisions"][METHODS[1]]["points"] - row["decisions"][METHODS[0]]["points"]
              for row in logs]
    return {"origins": len(logs), "excluded": dict(skipped),
            "results": {method: {
                **{field: sum(row["decisions"][method][field] for row in logs)
                   for field in ("points", "starting_xi_points", "bonus_points", "autosub_points", "vice_used")},
                "average_top20_7_plus": mean(r[0] for r in rank[method]) if rank[method] else None,
                "average_top20_10_plus": mean(r[1] for r in rank[method]) if rank[method] else None,
                "average_top20_outcomes": mean(r[2] for r in rank[method]) if rank[method] else None,
            } for method in METHODS},
            "accuracy_by_outcome_slice": {method: {
                key: {"n": n, "mae": ae/n, "rmse": (se/n)**.5, "bias": bias/n}
                for key, (n, ae, se, bias) in groups.items()}
                for method, groups in accuracy.items()},
            "goalkeeper_rotation": dict(keeper),
            "xi_disagreements": sum(
                set(row["decisions"][METHODS[0]]["xi"]) != set(row["decisions"][METHODS[1]]["xi"]) for row in logs),
            "captain_disagreements": sum(
                row["decisions"][METHODS[0]]["captain"] != row["decisions"][METHODS[1]]["captain"] for row in logs),
            "wins_losses_ties": [sum(x > 0 for x in deltas), sum(x < 0 for x in deltas), deltas.count(0)],
            "paired_delta_by_origin": deltas, "cumulative_delta": sum(deltas),
            "mean_delta_block_interval": paired_uncertainty(deltas), "per_origin": logs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.sources)
    print(json.dumps({"classification": "Exploratory fixed-squad selection, no verified market or continuous ownership",
                      "seasons": {season: evaluate_decisions(load(args.sources / season / "merged_gw.csv", digest))
                                  for season, digest in DIGESTS.items()}}, indent=2, sort_keys=True))
