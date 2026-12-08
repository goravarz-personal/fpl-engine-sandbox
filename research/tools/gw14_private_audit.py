"""Score a private, owner-verified GW14 lineup and an optional frozen Wildcard."""

import argparse
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path

from fpl_engine.chips import Chip
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.scoring import settle
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.scoring_distribution import checked_receipts

ROOT = Path(__file__).resolve().parents[2]


def bound_json(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Private input digest mismatch")
    return json.loads(raw)


def private_path(path):
    resolved = path.resolve()
    if resolved.is_relative_to(ROOT):
        raise ValueError("Keep private inputs and output outside the repository")
    return resolved


def score_selection(record, snapshot, outcomes):
    identity = (record["season"], record["week"], datetime.fromisoformat(record["deadline"]))
    if identity != (snapshot.season, snapshot.week, snapshot.deadline):
        raise ValueError("Private selection must match the audited deadline")
    chip = Chip(record["chip"]) if record.get("chip") else None
    hits = record["hit_points"]
    if type(hits) is not int or hits < 0 or (chip in {Chip.WILDCARD, Chip.FREE_HIT} and hits):
        raise ValueError("Invalid recorded hit deduction")
    starters, bench = tuple(record["starters"]), tuple(record["bench"])
    if any(type(pid) is not int or pid <= 0 for pid in (*starters, *bench, record["captain"], record["vice"])):
        raise ValueError("Private selection requires positive integer player IDs")
    if not set(starters + bench) <= outcomes.keys():
        raise ValueError("Official outcomes are incomplete for the private selection")
    score = settle(starters, bench, record["captain"], record["vice"], outcomes,
                   hit_points=hits, bench_boost=chip == Chip.BENCH_BOOST,
                   triple_captain=chip == Chip.TRIPLE_CAPTAIN)
    return asdict(score) | {"gross_points": score.points + hits, "hit_points": hits, "chip": chip}


def check_wildcard(actual, wildcard, snapshot, input_digests):
    if (wildcard.get("schema") != 1 or wildcard.get("hypothetical_draft") is not False
            or wildcard.get("chip") != Chip.WILDCARD
            or not before_deadline(datetime.fromisoformat(wildcard["frozen_at"]), snapshot.deadline)
            or not input_digests or not input_digests <= set(wildcard["input_digests"])):
        raise ValueError("Wildcard comparison requires an original deadline-bound frozen policy")
    ledger = actual.get("initial_state_sha256")
    if (not isinstance(ledger, str) or len(ledger) != 64
            or any(char not in "0123456789abcdef" for char in ledger)
            or wildcard.get("initial_state_sha256") != ledger):
        raise ValueError("Wildcard comparison requires the same documented initial private resources")
    # A matching full-squad fingerprint can be checked without disclosing paid prices.
    def initial_squad(record):
        owned = set(record["starters"]) | set(record["bench"])
        incoming, outgoing = set(record["incoming"]), set(record["outgoing"])
        if (not incoming <= owned or outgoing & owned or len(incoming) != len(outgoing)
                or len(incoming) != len(record["incoming"]) or len(outgoing) != len(record["outgoing"])):
            raise ValueError("Recorded transfers must reconcile with the final squad")
        return (owned - incoming) | outgoing

    if initial_squad(actual) != initial_squad(wildcard):
        raise ValueError("Wildcard and actual transfers imply different initial ownership")


def audit(actual, snapshot, outcomes, *, wildcard=None, input_digests=frozenset()):
    scored = score_selection(actual, snapshot, outcomes)
    observed = actual["official_net_points"]
    if type(observed) is not int or scored["points"] != observed:
        raise ValueError("Recorded official net points do not reconcile with the actual selection")
    report = {"classification": "Owner-verified actual selection scored against checked official outcomes",
              "actual": scored, "wildcard_status": "missing_original_same_resource_frozen_wildcard"}
    if wildcard is not None:
        check_wildcard(actual, wildcard, snapshot, input_digests)
        alternative = score_selection(wildcard, snapshot, outcomes)
        report.update(wildcard_status="scored_original_frozen_wildcard", wildcard=alternative,
                      wildcard_minus_actual=alternative["points"] - scored["points"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("actual", type=Path)
    parser.add_argument("actual_sha256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--wildcard", type=Path)
    parser.add_argument("--wildcard-sha256")
    parser.add_argument("--private-input-archive", type=Path)
    parser.add_argument("--private-input-sha256")
    args = parser.parse_args()
    if (args.wildcard is None) != (args.wildcard_sha256 is None):
        parser.error("--wildcard and --wildcard-sha256 must be provided together")
    if (args.private_input_archive is None) != (args.private_input_sha256 is None):
        parser.error("--private-input-archive and --private-input-sha256 must be provided together")
    output = private_path(args.output)
    actual = bound_json(private_path(args.actual), args.actual_sha256)
    alternative = bound_json(private_path(args.wildcard), args.wildcard_sha256) if args.wildcard else None
    archive = private_path(args.private_input_archive) if args.private_input_archive else GW14
    archive_digest = args.private_input_sha256 or SHA14
    snapshot, captures = read_input_archive(archive, archive_digest)
    if (snapshot.season, snapshot.week) != ("2026-27", 14):
        raise ValueError("This audit requires an archived 2026/27 GW14 origin")
    receipts = checked_receipts()
    labels = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
    input_digests = {captures[name][1].digest for name in ("players", "fixtures", "history")}
    report = audit(actual, snapshot, labels.players, wildcard=alternative, input_digests=input_digests)
    report["input_archive_sha256"] = archive_digest
    report["actual_sha256"] = args.actual_sha256
    report["wildcard_sha256"] = args.wildcard_sha256
    report["official_settlement_sha256"] = {key: value[1].digest for key, value in receipts.items()}
    descriptor = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as target:
        json.dump(report, target, sort_keys=True, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
