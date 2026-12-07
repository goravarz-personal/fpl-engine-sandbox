"""Compare admitted usage prior support without fabricating player history."""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import json
from math import ceil
from statistics import mean

from fpl_engine.input_archive import read_input_archive
from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage
from research.tools.position_event_forecasts import run_origin as event_origin


def empirical_support(observations):
    values = sorted(minutes for _, minutes in observations)
    if not values:
        return None
    return {
        "n": len(values),
        "empirical_minutes_p10_p90": [values[ceil(len(values) * fraction) - 1] for fraction in (.1, .9)],
        "estimate": asdict(minutes_forecast(observations)),
    }


def run_origin(path, digest):
    snapshot, receipts = read_input_archive(path, digest)
    labels = usage_labels(snapshot, receipts)
    market = {p.player_id: p for p in snapshot.players}
    identities = {}
    context_coverage(snapshot, json.loads(receipts["raw_bootstrap"][0]), appearances=identities)
    player, position, team_role, league = defaultdict(list), defaultdict(list), defaultdict(list), []
    for label in labels:
        pid = label.player_id
        info = market[pid]
        row = (label.starts, label.minutes)
        league.append(row)
        player[pid].append(row)
        position[info.position].append(row)
        identity = identities.get((pid, label.fixture_id), ())
        if len(identity) == 1 and identity[0][0] == info.club:
            team_role[info.club, info.position].append(row)
    event = event_origin(path, digest, keeper_preview=True, score_outfield=True, diagnose_coverage=True)
    gaps = Counter()
    pool = Counter()
    summaries = {}
    for pid, info in market.items():
        personal = player[pid][-5:]
        reasons = event["coverage_reasons"][pid]
        if "insufficient_usage_history" in reasons or "missing_usage_or_form" in reasons:
            if not personal:
                gaps["without_admitted_player_labels"] += 1
            elif not any(minutes for _, minutes in personal):
                gaps["only_zero_minutes_in_recent_labels"] += 1
            else:
                gaps["positive_minutes_without_complete_scoring_history"] += 1
        source = "team_position" if len(team_role[info.club, info.position]) >= 20 else "position"
        values = team_role[info.club, info.position] if source == "team_position" else position[info.position]
        if not values:
            source, values = "league", league
        if not values:
            pool["no_admitted_prior"] += 1
            continue
        pool[("prior_only_" if not personal else "has_personal_") + source] += 1
        summaries[pid] = {
            "personal_observations": len(personal),
            "all_recent_minutes_zero": bool(personal) and not any(minutes for _, minutes in personal),
            "source": source,
            "observed_role": ("insufficient" if len(personal) < 3 else
                              "frequent_starter" if sum(starts for starts, _ in personal) / len(personal) >= .8
                              else "mixed_or_substitute"),
            "prior": empirical_support(values),
            "position_prior": empirical_support(position[info.position]),
            "personal_shrunk": asdict(minutes_forecast(personal, prior=counts(values), prior_weight=3)),
        }
    return {"week": snapshot.week, "sha256": digest, "labels": len(labels), "counts": dict(pool),
            "usage_gap_players": dict(gaps), "league_prior": empirical_support(league),
            "players": summaries}


def run():
    return {"classification": "Forecast support only, empirical intervals are not calibrated",
            "origins": [run_origin(path, digest) for path, digest in ((GW13, SHA13), (GW14, SHA14))]}


def compact(report):
    for origin in report["origins"]:
        groups = defaultdict(list)
        for item in origin.pop("players").values():
            groups[item["source"], item["observed_role"]].append(item)
        origin["cohorts"] = [
            {"source": source, "observed_role": role, "players": len(items),
             "mean_minutes": mean(row["personal_shrunk"]["expected_minutes"] for row in items),
             "mean_position_prior_minutes": mean(row["position_prior"]["estimate"]["expected_minutes"]
                                                 for row in items if row["position_prior"])
             if any(row["position_prior"] for row in items) else None,
             "mean_empirical_minutes_width": mean(
                 row["prior"]["empirical_minutes_p10_p90"][1] - row["prior"]["empirical_minutes_p10_p90"][0]
                 for row in items),
             } for (source, role), items in sorted(groups.items())
        ]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="include all per-player prior vectors")
    report = run()
    print(json.dumps(report if parser.parse_args().full else compact(report),
                     sort_keys=True, separators=(",", ":")))
