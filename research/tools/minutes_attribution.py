"""Decompose observed decisions without refitting the usage models."""
import json
from pathlib import Path

SOURCE = Path("experiments/diagnostics/minutes-decisions-early-rounds.json")


def compare(season):
    baseline = season["per_origin"]["recent_five"]
    result = {}
    for key in ("short_usage", "long_usage"):
        pairs = zip(baseline, season["per_origin"][key], strict=True)
        decisions = []
        for a, b in pairs:
            if a["week"] != b["week"]:
                raise ValueError("Expected common matched weeks")
            captain = b["captain_points"] - a["captain_points"]
            autosub = b["autosub_points"] - a["autosub_points"]
            net = b["points"] - a["points"]
            decisions.append({"week": a["week"], "xi_changed": set(a["xi"]) != set(b["xi"]),
                              "captain_changed": a["captain"] != b["captain"],
                              "vice_changed": a["vice"] != b["vice"],
                              "bench_changed": a["bench"] != b["bench"],
                              "xi_points_delta": net - captain - autosub,
                              "captain_points_delta": captain, "autosub_points_delta": autosub,
                              "net_delta": net})
        result[key] = {"origins": decisions,
                       "totals": {field: sum(row[field] for row in decisions)
                                  for field in decisions[0] if field != "week"}}
    return result


def run():
    data = json.loads(SOURCE.read_bytes())
    return {"classification": "Accounting decomposition of already observed exploratory decisions",
            "seasons": {name: compare(value) for name,value in data["seasons"].items()}}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
