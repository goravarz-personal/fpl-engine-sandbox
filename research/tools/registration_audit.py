"""Distinguish explicitly listed unused players from missing club evidence."""

from collections import Counter
import json

from fpl_engine.input_archive import read_input_archive
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage


def classify(label, club, match_squads):
    if label.fixture_id not in match_squads:
        return "no_admitted_match_sheet"
    clubs = match_squads[label.fixture_id].get(label.player_id, set())
    if not clubs:
        return "omitted_or_unmapped"
    if clubs != {club}:
        return "conflicting_club_identity"
    return "named_unused" if label.minutes == 0 else "named_appearance"


def run_origin(path, digest):
    snapshot, receipts = read_input_archive(path, digest)
    labels = usage_labels(snapshot, receipts)
    market = {p.player_id: p.club for p in snapshot.players}
    match_squads = {}
    source = context_coverage(snapshot, json.loads(receipts["raw_bootstrap"][0]), match_squads=match_squads)
    counts = {"zero_minutes": Counter(), "positive_minutes": Counter()}
    for row in labels:
        stratum = "positive_minutes" if row.minutes else "zero_minutes"
        counts[stratum][classify(row, market[row.player_id], match_squads)] += 1
    return {"week": snapshot.week, "input_sha256": digest,
            "context_sha256": source["archive_sha256"], "admitted_match_sheets": len(match_squads),
            "outcome_label_counts": counts}


def run():
    return {"classification": "Archived match-squad evidence; omitted players have unknown registration",
            "origins": [run_origin(path, digest) for path, digest in ((GW13, SHA13), (GW14, SHA14))]}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
