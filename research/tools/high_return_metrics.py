"""Common-cohort ranking metrics for independently admitted forecast/outcome rows."""

from collections import defaultdict
from math import isfinite
from statistics import mean


def rank_metrics(vectors, actual, positions, minutes, *, top=20):
    """Score matched rows after the caller verifies the freeze and outcomes.

    Observed minutes define diagnostic slices only. They never affect the
    original ranking for the complete position cohort.
    """
    if type(top) is not int or top < 1 or not vectors:
        raise ValueError("Expected a positive cutoff and at least one forecast")
    shared = [pid for pid in sorted(actual)
              if pid in positions and pid in minutes
              and all(v.get(pid) is not None and isfinite(v[pid]) for v in vectors.values())]
    groups = defaultdict(list)
    for pid in shared:
        groups[positions[pid]].append(pid)
        if positions[pid] != "GK":
            groups["outfield"].append(pid)
    result = {}
    for group, players in sorted(groups.items()):
        result[group] = {}
        for name, forecast in vectors.items():
            ranked = sorted(players, key=lambda pid: (-forecast[pid], pid))
            selected = ranked[:top]
            high = {}
            for threshold in (7, 10):
                total = sum(actual[p] >= threshold for p in players)
                hits = sum(actual[p] >= threshold for p in selected)
                high[str(threshold)] = {"hits": hits, "actual_count": total,
                                        "precision": hits / len(selected),
                                        "recall": hits / total if total else None}
            reliable = [p for p in players if minutes[p] >= 60]
            result[group][name] = {
                "n": len(players), "top_n": len(selected), "high_return": high,
                "captain_actual_points": actual[selected[0]],
                "mean_selected_actual_points": mean(actual[p] for p in selected),
                "mae": mean(abs(forecast[p] - actual[p]) for p in players),
                "bias": mean(forecast[p] - actual[p] for p in players),
                "minutes_60_plus_n": len(reliable),
                "minutes_60_plus_mae": mean(abs(forecast[p] - actual[p]) for p in reliable)
                if reliable else None,
            }
    return {"common_observations": len(shared), "unmatched_outcomes": len(actual) - len(shared),
            "status": "checked_outcomes_scored" if shared else "no_eligible_outcomes", "groups": result}
