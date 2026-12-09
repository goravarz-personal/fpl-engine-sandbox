"""Measure which commentary features survive the checked fixture cutoff."""

from datetime import datetime
import argparse
from collections import Counter
import json
from pathlib import Path

from fpl_engine.forecast import before_deadline
from research.tools.historical_context_readiness import load_index
from research.tools.player_commentary_evidence import MANIFEST, run


def coverage(report, deadline):
    receipts = [row for row in report["fixtures"].values()
                if before_deadline(datetime.fromisoformat(row["available_at"]), deadline)]
    exact = [row for row in receipts if len(row["teams"]) == 2 and all(
        side["attempts_reconciled"] and side["on_target_reconciled"] for side in row["teams"].values())]
    mapped_attempt_players = {row["fpl_id_crosswalk"][pid] for row in exact
                              for pid in row["provider_player_attempts"] if pid in row["fpl_id_crosswalk"]}
    pairs = [pair for row in receipts for pair in row["text_verified_shooter_keeper_pairs"]
             if {pair["shooter"], pair["keeper"]} <= row["fpl_id_crosswalk"].keys()]
    return {
        "known_returned_fixtures": len(receipts),
        "both_team_totals_reconciled_fixtures": len(exact),
        "unique_mapped_shooters_in_reconciled_fixtures": len(mapped_attempt_players),
        "positive_mapped_shooter_keeper_links": len(pairs),
    }


def readiness(cache):
    snapshot, bootstrap = load_index()
    report = run(cache, MANIFEST)
    target_weeks = {14, snapshot.week}
    return {
        "classification": "Coverage only; absent events or players remain unknown",
        "commentary_manifest_sha256": report["commentary_manifest_sha256"],
        "origins": {event["id"]: coverage(report, datetime.fromisoformat(event["deadline_time"]))
                    for event in bootstrap["events"] if event["id"] in target_weeks},
    }


def repeated_coverage(reports, deadline):
    fixtures = {}
    for report in reports:
        if fixtures.keys() & report["fixtures"].keys():
            raise ValueError("Commentary batches overlap")
        fixtures.update(report["fixtures"])
    exposures = Counter()
    for row in fixtures.values():
        if not before_deadline(datetime.fromisoformat(row["available_at"]), deadline):
            continue
        if len(row["teams"]) != 2 or not all(side["attempts_reconciled"] and side["on_target_reconciled"]
                                           for side in row["teams"].values()):
            continue
        crosswalk = row["fpl_id_crosswalk"]
        exposures.update({crosswalk[pid] for pid in row["provider_player_attempts"] if pid in crosswalk})
    return coverage({"fixtures": fixtures}, deadline) | {
        "players_with_positive_shots_in_multiple_reconciled_fixtures": sum(n >= 2 for n in exposures.values())
    }


def two_round_readiness(gw14, gw13):
    snapshot, bootstrap = load_index()
    reports = [run(cache, week=week) for cache, week in ((gw13, 13), (gw14, 14))]
    return {
        "classification": "Two-round positive event readiness; absence is unknown",
        "commentary_manifest_sha256": [item["commentary_manifest_sha256"] for item in reports],
        "origins": {event["id"]: repeated_coverage(reports, datetime.fromisoformat(event["deadline_time"]))
                    for event in bootstrap["events"] if event["id"] in {13, 14, snapshot.week}},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--gw13-cache", type=Path)
    args = parser.parse_args()
    result = two_round_readiness(args.cache, args.gw13_cache) if args.gw13_cache else readiness(args.cache)
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
