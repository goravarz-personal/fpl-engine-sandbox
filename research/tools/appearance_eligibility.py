"""Audit first-observed receipt coverage without backdating results."""
from collections import defaultdict
import json

from fpl_engine.usage_inputs import official_usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14


def audit(cohorts, deadlines):
    by_key, by_week = defaultdict(list), defaultdict(set)
    keys = []
    for labels in cohorts:
        current = set()
        for row in labels:
            key = (row.week, row.fixture_id, row.player_id)
            if key in current:
                raise ValueError("Duplicate label in source cohort")
            current.add(key)
            by_key[key].append(row)
            by_week[row.week].add(key)
        keys.append(current)
    results = []
    for week, rows in sorted(by_week.items()):
        earliest = {key: min(r.available_at for r in by_key[key]) for key in rows}
        cutoff = deadlines[week]
        before = sum(ts < cutoff for ts in earliest.values())
        prior_at_deadline = sum(
            min(r.available_at for r in candidates) < cutoff
            for key, candidates in by_key.items() if key[0] < week
        )
        results.append({"gameweek": week, "unique_outcome_labels": len(rows),
                        "deadline": cutoff.isoformat(), "first_retained_receipt": min(earliest.values()).isoformat(),
                        "target_labels_before_own_deadline": before,
                        "earlier_labels_available_before_deadline": prior_at_deadline})
    shared = set.intersection(*keys)
    disagreements = sum(len({(r.starts, r.minutes, r.points) for r in by_key[key]}) > 1 for key in shared)
    return {"raw_cohort_sizes": [len(x) for x in keys], "common_keys": len(shared),
            "distinct_keys": len(by_key), "common_keys_with_revised_values": disagreements,
            "earlier_rounds": results}


if __name__ == "__main__":
    from datetime import datetime

    from fpl_engine.input_archive import read_input_archive

    _, a = official_usage_labels(GW13, SHA13)
    _, b = official_usage_labels(GW14, SHA14)
    _, captures = read_input_archive(GW13, SHA13)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    deadlines = {row["id"]: datetime.fromisoformat(row["deadline_time"]) for row in bootstrap["events"]}
    result = audit((a, b), deadlines)
    result["source_sha256"] = {"GW13": SHA13, "GW14": SHA14}
    result["classification"] = "Earliest retained receipt, no claim of original public release"
    print(json.dumps(result, indent=2))
