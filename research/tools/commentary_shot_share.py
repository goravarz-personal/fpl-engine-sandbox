"""Explore repeatability of positive player shot shares in verified match records."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean

from research.tools.player_commentary_evidence import captures, run


def fixture_samples(week, report):
    for fid, _, evidence, _ in captures(week):
        row = report["fixtures"].get(fid)
        if row is None or not all(side["attempts_reconciled"] and side["on_target_reconciled"]
                                  for side in row["teams"].values()):
            continue
        for side in ("home", "away"):
            shots = row["teams"][side]["official_team_statistics"]["attempts"]
            if not shots:
                continue
            for entry in evidence["lineups"][f"{side}_team"]["players"]:
                pid = str(entry["id"])
                recorded = row["provider_player_attempts"].get(pid)
                mapped = row["fpl_id_crosswalk"].get(pid)
                if mapped is not None and recorded and recorded["attempts"] > 0:
                    yield mapped, entry["position"], recorded["attempts"] / shots


def replay(rounds):
    personal, positional = defaultdict(list), defaultdict(list)
    report = {}
    for week, samples in sorted(rounds.items()):
        scores, coverage = defaultdict(list), Counter()
        for player, _, share in samples:
            coverage["positive_target_samples"] += 1
            records = personal[player]
            if not records:
                continue
            role = records[-1][0]
            prior = [value for pid, value in positional[role] if pid != player]
            if not prior:
                continue
            own = [value for _, value in records[-5:]]
            pooled = mean(prior)
            shrunk = (sum(own) + 3 * pooled) / (len(own) + 3)
            for group in ("all", role):
                scores[group].append((share, pooled, mean(own), shrunk))
        report[week] = {"coverage": dict(coverage), "by_previous_position": {
            role: {"n": len(rows), **{
                name: mean(abs(r[index] - r[0]) for r in rows)
                for index, name in enumerate(("role_prior_mae", "own_recent_mae", "shrunk_mae"), 1)
            }} for role, rows in sorted(scores.items())
        }}
        for player, role, share in samples:
            personal[player].append((role, share))
            positional[role].append((player, share))
    return report


def evaluate(caches):
    evidence = {week: run(cache, week=week) for week, cache in caches.items()}
    rounds = {week: list(fixture_samples(week, report)) for week, report in evidence.items()}
    return {
        "classification": "Retrospective positive-shot share conditional on observed target shots; no first-publication or zero-shot evidence",
        "receipt_manifests": {week: report["commentary_manifest_sha256"] for week, report in evidence.items()},
        "rounds": replay(rounds),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    weeks = range(8, 15)
    for week in weeks:
        parser.add_argument(f"--gw{week}-cache", type=Path, required=True)
    args = parser.parse_args()
    caches = {week: getattr(args, f"gw{week}_cache") for week in weeks}
    print(json.dumps(evaluate(caches), sort_keys=True, separators=(",", ":")))
