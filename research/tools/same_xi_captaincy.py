"""Season-ordered armband-only replay and archived official ep_next benchmark."""

import argparse
from collections import Counter
from itertools import permutations
import json
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import draft_squad
from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.component_form_replay import ADDITIONAL_2022
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty
from research.tools.joint_score_distribution import read_checked
from research.tools.joint_score_ownership import act
from research.tools.official_points_benchmark import official_vectors
from research.tools.position_form_attribution import form_estimates

FIXED = .375
WEIGHTS = (0, .2, FIXED, .6, 1)
NAMES = ("recent_five", "own_older_fixed", "own_older_walk_forward")


def bonus(pair, actual):
    captain, vice = pair
    credited = next((pid for pid in (captain, vice) if actual[pid].appeared), None)
    return {"captain": captain, "vice": vice, "credited": credited,
            "bonus": actual[credited].points if credited is not None else 0}


def summarize(weeks, *, uncertainty=True):
    base = [week["policies"]["recent_five"]["bonus"] for week in weeks]
    results = {}
    for name in weeks[0]["policies"] if weeks else ():
        entries = [week["policies"][name] for week in weeks]
        deltas = [row["bonus"] - comparator for row, comparator in zip(entries, base, strict=True)]
        roles = Counter(row["role"] for row in entries)
        by_role = {role: sum(row["bonus"] for row in entries if row["role"] == role) for role in roles}
        results[name] = {"bonus": sum(row["bonus"] for row in entries), "delta": sum(deltas),
                         "regret": sum(row["regret"] for row in entries),
                         "captain_role_picks": roles, "bonus_by_nominated_captain_role": by_role,
                         "changed_pairs": sum((row["captain"], row["vice"]) !=
                                              (week["policies"]["recent_five"]["captain"],
                                               week["policies"]["recent_five"]["vice"])
                                              for row, week in zip(entries, weeks, strict=True)),
                         "same_xi_paired_delta_interval": paired_uncertainty(deltas) if uncertainty else None}
    return results


def add_context(pairs, actual, xi):
    best = max(bonus(pair, actual)["bonus"] for pair in permutations(xi, 2))
    result = {}
    for name, pair in pairs.items():
        value = bonus(pair, actual)
        result[name] = value | {"regret": best - value["bonus"], "role": actual[pair[0]].position}
    return result


def choose_weight(totals):
    return max(WEIGHTS, key=lambda weight: (totals[weight], -weight))


def completed_season(rows, prior_totals):
    learned_weight = choose_weight(prior_totals)
    new_totals, weeks = Counter(), []

    def observe(week, previous, target):
        owned = fixed_squad(previous)
        if not owned or not owned.keys() <= target.keys():
            return
        forms = form_estimates({pid: previous[pid] for pid in owned})
        baseline = {pid: forms[pid][1]["recent_five"] for pid in owned}
        fixed = {pid: forms[pid][1]["own_older"] for pid in owned}
        xi, *_ = lineup(owned, baseline)
        actual = {pid: outcome(owned[pid], target[pid]) for pid in xi}
        pairs = {}
        for weight in WEIGHTS:
            blended = {pid: baseline[pid] + weight / FIXED * (fixed[pid] - baseline[pid]) for pid in xi}
            pair = sorted(xi, key=lambda pid: (-blended[pid], pid))[:2]
            new_totals[weight] += bonus(pair, actual)["bonus"]
            pairs[weight] = pair
        policies = add_context(dict(zip(NAMES, (pairs[0], pairs[FIXED], pairs[learned_weight]), strict=True)),
                               actual, xi)
        weeks.append({"week": week, "xi": xi, "policies": policies})

    evaluate(rows, compare_decisions=observe)
    # Only the caller can publish these training totals to the next season.
    return {"selected_weight": learned_weight, "prior_training_totals": dict(prior_totals),
            "weeks": weeks, "metrics": summarize(weeks)}, new_totals


def official():
    sources = ((GW13, SHA13, "gw13-checked-receipts.zip"), (GW14, SHA14, "gw14-checked-receipts.zip"))
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    outcomes = []
    state, previous = None, None
    for path, digest, checked in sources:
        snapshot, captures = read_input_archive(path, digest)
        if previous is not None and (
            snapshot.season != previous.season or snapshot.week != previous.week + 1
            or not before_deadline(previous.deadline, snapshot.players_captured_at)
            or not before_deadline(previous.deadline, snapshot.fixtures_captured_at)
        ):
            raise ValueError("Common XI ownership requires consecutively refreshed markets")
        previous = snapshot
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        vectors, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        if state is None:
            state = draft_squad(vectors, 1000)
        state, selection = act(snapshot, vectors, state, rules)
        xi = selection["xi"]
        provider, coverage = official_vectors(snapshot, captures["raw_bootstrap"], vectors)
        expected = {row.player.player_id for row in provider if row.weekly_points[0] is not None}
        receipts = read_checked(ROOT / checked)
        labels = checked_fixture_outcomes(snapshot, receipts)
        common = set(xi)
        missing = common - (expected & labels.players.keys())
        entry = {"week": snapshot.week, "source_sha256": digest, "xi": xi,
                 "ep_next_player_coverage": coverage,
                 "settlement_sha256": {name: receipt.digest for name, (_, receipt) in receipts.items()},
                 "older_model_supported": len({row.week for row in snapshot.history}) > 5}
        if missing:
            outcomes.append(entry | {"missing_ids": sorted(missing)})
            continue
        pairs = {"recent_five": (selection["captain"], selection["vice"]),
                 "official_ep_next": select_captains(xi, provider, snapshot)}
        outcomes.append(entry | {"policies": add_context(pairs, labels.players, xi)})
    admitted = [row for row in outcomes if "policies" in row]
    return {"classification": "Archived verified deadline and checked outcomes, retrospective common XI",
            "older_model_scope": "Excluded where older rounds are unavailable",
            "weeks": outcomes, "metrics": summarize(admitted, uncertainty=False)}


def run(root, older):
    paths = {season: (root / season / "merged_gw.csv", digest) for season, digest in DIGESTS.items()}
    paths["2022-23"] = older, ADDITIONAL_2022
    prior_totals = Counter(dict.fromkeys(WEIGHTS, 0))
    seasons = {}
    for season, (path, digest) in sorted(paths.items()):
        seasons[season], next_totals = completed_season(load(path, digest), prior_totals)
        prior_totals.update(next_totals)
    return {"exploratory": {"classification": "Completed-match replays; historical availability and markets unverified",
                            "weights": WEIGHTS, "source_sha256": {s: v[1] for s, v in paths.items()},
                            "seasons": seasons}, "official": official()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("season_2022", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_root, args.season_2022), sort_keys=True, separators=(",", ":")))
