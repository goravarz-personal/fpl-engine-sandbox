"""Measure which commentary features survive the checked fixture cutoff."""

from datetime import datetime
import json
from pathlib import Path
import sys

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


if __name__ == "__main__":
    print(json.dumps(readiness(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
