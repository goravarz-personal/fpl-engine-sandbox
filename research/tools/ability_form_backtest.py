"""Exploratory chronological points/finishing replay on pinned completed-match data."""

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

GOAL_VALUE = {"GK": 10, "DEF": 6, "MID": 5, "FWD": 4}
COMMIT = "7ca01d3821a68ced454cd1f2195be40ed697629b"
DIGESTS = {
    "2023-24": "e9c09c8856f1c86b4f920f46ddd5033af83409439dfda53be925df2a3e7c8a9e",
    "2024-25": "5bbbcba6353b4c72ad273adcc8e3aa451946a826564679788f45b1cb3325b84e",
    "2025-26": "0d09f1f1cb1b5520ec8e2f25238aa652efe2a263d8ca7cb2b6538b27bf86727d",
}


def download(root):
    """Fetch only the pinned evaluation bytes if they are absent locally."""
    base = f"https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/{COMMIT}/data"
    for season, digest in DIGESTS.items():
        target = root / season / "merged_gw.csv"
        if target.exists():
            continue
        with urlopen(f"{base}/{season}/gws/merged_gw.csv", timeout=30) as response:
            payload = response.read(20_000_001)
        if sha256(payload).hexdigest() != digest:
            raise ValueError(f"Unexpected downloaded source digest for {season}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(payload)


def load(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected completed-match source digest")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def predictions(history):
    ordered = sorted(history.items())
    recent, longer = ordered[-5:], ordered[-12:]

    def summed(group, field):
        return sum(float(row[field]) for row in group)

    points = [summed(group, "total_points") for _, group in recent]
    base = mean(points)
    weights = [2 ** (-(ordered[-1][0] - week) / 4) for week, _ in longer]
    old = [r for _, group in longer for r in group]
    current = [r for _, group in recent for r in group]
    minutes = summed(old, "minutes")
    role = recent[-1][1][-1]["position"]
    # The longer xG rate is the finishing prior; the recent actual goals
    # are retained alongside 450 minutes of that same player's prior.
    prior_rows = [r for _, group in longer[:-5] for r in group]
    prior_minutes = summed(prior_rows, "minutes")
    xg_rate = summed(prior_rows, "expected_goals") / prior_minutes if prior_minutes else None
    xg_adjusted = base
    if role != "GK" and minutes > 0 and xg_rate is not None:
        goals = summed(current, "goals_scored")
        recent_minutes = summed(current, "minutes")
        rate = (goals + 450 * xg_rate) / (recent_minutes + 450)
        xg_adjusted += GOAL_VALUE[role] * (rate * recent_minutes - goals) / len(recent)
    return role, {"recent_five": base, "longer_twelve": mean(summed(g, "total_points") for _, g in longer),
                  "ewma_half_life_four": sum(w*summed(g, "total_points") for w, (_, g) in zip(weights, longer))/sum(weights),
                  "older_xg_finishing_prior": xg_adjusted}


def summarize(rows):
    result = {}
    for method in rows[0][2]:
        pairs = [(forecast[method], actual) for _, actual, forecast in rows]
        errors = [projected-actual for projected, actual in pairs]
        result[method] = {"mae": mean(map(abs, errors)), "rmse": mean(e*e for e in errors)**.5,
                          "bias": mean(errors)}
    return result


def eligible_training(round_id, origin, kickoff, cutoff):
    return round_id < origin and kickoff + timedelta(hours=4) < cutoff


def evaluate(rows, *, compare_decisions=None, origin_weeks=None):
    table, seen = defaultdict(list), {}
    coverage = defaultdict(int)
    for row in rows:
        position = row["position"]
        if position not in GOAL_VALUE:
            continue
        week = int(row["GW"])
        if not row["kickoff_time"] or any(row[field] == "" for field in
                                          ("expected_goals", "goals_scored", "minutes", "total_points")):
            continue
        identifier = int(row["element"]), int(row["fixture"])
        if identifier in seen:
            if seen[identifier] != row:
                raise ValueError("Conflicting duplicate player-fixture identity")
            coverage["exact_duplicate_rows_removed"] += 1
            continue
        seen[identifier] = row
        row = row | {"time": datetime.fromisoformat(row["kickoff_time"])}
        table[week].append(row)
        coverage["matched_player_fixture_rows"] += 1
        for field in ("expected_goals", "expected_assists", "expected_goals_conceded",
                      "saves", "starts", "defensive_contribution"):
            coverage[field] += bool(row.get(field))
    evaluated, tails, origin_log = [], defaultdict(list), []
    for week in sorted(table):
        if (origin_weeks is None and week < 13) or (origin_weeks is not None and week not in origin_weeks):
            continue
        cutoff = min(row["time"] for row in table[week]) - timedelta(days=1)
        previous, target = defaultdict(lambda: defaultdict(list)), defaultdict(list)
        for round_id in sorted(table):
            for row in table[round_id]:
                pid = int(row["element"])
                if eligible_training(round_id, week, row["time"], cutoff):
                    previous[pid][round_id].append(row)
                elif round_id == week:
                    target[pid].append(row)
        if compare_decisions is not None:
            compare_decisions(week, previous, target)
        pairs = []
        for pid, actual in sorted(target.items()):
            hist = previous[pid]
            if len(hist) < 6:
                continue
            role, forecast = predictions(hist)
            pairs.append((role, sum(int(row["total_points"]) for row in actual), forecast))
        if not pairs:
            continue
        origin_log.append(week)
        evaluated.extend(pairs)
        for method in pairs[0][2]:
            ranked = sorted(pairs, key=lambda row: -row[2][method])
            tails[method].append((sum(y >= 7 for _, y, _ in ranked[:20]),
                                  sum(y <= 2 for _, y, _ in ranked[-20:])))
    return {"coverage": dict(coverage), "origin_weeks": origin_log, "evaluated": len(evaluated),
            "metrics": summarize(evaluated) if evaluated else {},
            "by_position": {p: summarize(selected) for p in GOAL_VALUE
                            if (selected := [row for row in evaluated if row[0] == p])},
            "average_tail_hits_of_twenty": {
                m: {"seven_plus": mean(r[0] for r in groups), "two_or_less": mean(r[1] for r in groups)}
                for m, groups in tails.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download(args.source_root)
    print(json.dumps({"classification": "Exploratory completed-match evaluation; publication and candidate market unverified",
                      "source_commit": COMMIT, "seasons": {
                          season: evaluate(load(args.source_root / season / "merged_gw.csv", digest))
                          for season, digest in DIGESTS.items()}}, indent=2, sort_keys=True))
