"""Stress-test concentration of fixed same-XI captaincy gains."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from research.tools.ability_form_backtest import DIGESTS, evaluate, load
from research.tools.component_form_replay import ADDITIONAL_2022
from research.tools.form_decisions import fixed_squad, lineup, outcome, paired_uncertainty
from research.tools.position_form_attribution import form_estimates
from research.tools.same_xi_captaincy import bonus

POLICIES = ("recent_five", "own_older_fixed")
REFERENCE = Path("experiments/diagnostics/same-xi-captaincy.json")


def dominant(nominations):
    return min(nominations, key=lambda pid: (-nominations[pid], pid), default=None)


def armbands(xi, estimates, omit=None):
    eligible = [pid for pid in xi if pid != omit]
    return tuple(sorted(eligible, key=lambda pid: (-estimates[pid], pid))[:2])


def impact(origins, omitted):
    comps = []
    for origin, omit in zip(origins, omitted, strict=True):
        xi, actual = origin["xi"], origin["actual"]
        policies = {name: bonus(armbands(xi, projections, omit), actual)
                    for name, projections in origin["estimates"].items()}
        comps.append({"week": origin["week"], "omitted": omit, "policies": policies})
    deltas = [row["policies"]["own_older_fixed"]["bonus"] - row["policies"]["recent_five"]["bonus"]
              for row in comps]
    return {"weeks": comps, "net_delta": sum(deltas),
            "paired_weekly_delta_interval": paired_uncertainty(deltas),
            "captain_bonus": {name: sum(row["policies"][name]["bonus"] for row in comps)
                              for name in POLICIES}}


def season(rows, reference):
    origins, previously_nominated = [], Counter()

    def observe(week, previous, target):
        owned = fixed_squad(previous)
        if not owned:
            return
        forms = form_estimates({pid: previous[pid] for pid in owned})
        estimates = dict(zip(POLICIES, (
            {pid: forms[pid][1]["recent_five"] for pid in owned},
            {pid: forms[pid][1]["own_older"] for pid in owned},
        ), strict=True))
        xi, *_ = lineup(owned, estimates["recent_five"])
        causal_omit = dominant(previously_nominated)
        previously_nominated[armbands(xi, estimates["recent_five"])[0]] += 1
        if not owned.keys() <= target.keys():
            return
        origins.append({"week": week, "xi": xi, "estimates": estimates, "causal_omit": causal_omit,
                        "actual": {pid: outcome(owned[pid], target[pid]) for pid in xi}})

    evaluate(rows, compare_decisions=observe)
    unchanged = impact(origins, [None] * len(origins))
    def paired_rows(weeks):
        return [(row["week"], tuple(row["policies"][name][key] for name in POLICIES
                                   for key in ("captain", "vice", "bonus"))) for row in weeks]

    if paired_rows(unchanged["weeks"]) != paired_rows(reference["weeks"]):
        raise ValueError("Unrestricted replay did not reproduce the saved captain choices and outcomes")
    nominations = {name: Counter(row["policies"][name]["captain"] for row in unchanged["weeks"])
                   for name in POLICIES}
    leader = dominant(nominations["recent_five"])
    exposed = [leader in {choice[key] for choice in row["policies"].values() for key in ("captain", "vice")}
               for row in unchanged["weeks"]]
    exposed_delta = sum(row["policies"]["own_older_fixed"]["bonus"] - row["policies"]["recent_five"]["bonus"]
                        for row, involved in zip(unchanged["weeks"], exposed, strict=True) if involved)
    return {"season_leader": leader, "nominations": nominations,
            "original": unchanged, "fixed_season_leader_exclusion": impact(origins, [leader] * len(origins)),
            "prior_origin_leader_exclusion": impact(origins, [o["causal_omit"] for o in origins]),
            "original_delta_attribution": {"leader_in_either_pair_n": sum(exposed),
                                           "leader_in_neither_pair_n": len(origins) - sum(exposed),
                                           "leader_in_either_pair_delta": exposed_delta,
                                           "leader_in_neither_pair_delta": unchanged["net_delta"] - exposed_delta}}


def run(root, older):
    source = REFERENCE.read_bytes()
    reference = json.loads(source)["exploratory"]["seasons"]
    paths = {s: (root / s / "merged_gw.csv", digest) for s, digest in DIGESTS.items()}
    paths["2022-23"] = older, ADDITIONAL_2022
    return {
        "classification": "Exploratory completed-match season stress; historical markets and availability unverified",
        "reference_sha256": sha256(source).hexdigest(),
        "source_sha256": {s: digest for s, (_, digest) in paths.items()},
        "fixed_season_scope": "Season-wide planned nominations locate concentration retrospectively. No outcomes choose the omission.",
        "prior_origin_scope": "Omission uses only earlier planned baseline nominations, even when an earlier outcome is missing.",
        "seasons": {s: season(load(path, digest), reference[s]) for s, (path, digest) in sorted(paths.items())},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("season_2022", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source_root, args.season_2022), sort_keys=True, separators=(",", ":")))
