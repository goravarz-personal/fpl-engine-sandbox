"""Score fixed usage priors on checked labels from a digest-pinned origin."""

import argparse
from datetime import datetime
import json
from pathlib import Path
from types import SimpleNamespace

from fpl_engine.appearance_audit import score_usage
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.snapshots import CaptureEvidence
from research.tools.appearance_checkpoint import GW13, SHA13
from research.tools.usage_prior_coverage import run_origin

POLICIES = ("league", "position", "team_or_position", "recent_shrunk")


def evaluate(snapshot, prior, receipts):
    outcomes = checked_fixture_outcomes(snapshot, receipts)
    league = prior["league_prior"]["estimate"]
    joined, zero_history = [], []
    for row in json.loads(receipts["event"][0])["elements"]:
        pid = row["id"]
        starts = row["stats"].get("starts")
        if pid not in outcomes.players or len(row["explain"]) != 1 or starts not in (0, 1):
            continue
        entry = prior["players"].get(pid)
        if not entry or entry["position_prior"] is None:
            continue
        forecasts = {"league": league, "position": entry["position_prior"]["estimate"],
                     "team_or_position": entry["prior"]["estimate"],
                     "recent_shrunk": entry["personal_shrunk"]}
        actual = SimpleNamespace(starts=starts, minutes=outcomes.minutes[pid])
        record = (forecasts, actual)
        joined.append(record)
        if entry["all_recent_minutes_zero"]:
            zero_history.append(record)
    return {
        "classification": f"Archived predeadline predictors and checked GW{prior.get('week', 13)} outcomes, retrospective",
        "source_sha256": prior.get("sha256", SHA13),
        "settlement_sha256": {name: receipt.digest for name, (_, receipt) in receipts.items()},
        "all": score_usage(joined, POLICIES),
        "recent_zero_minutes": score_usage(zero_history, POLICIES),
    }


def run(directory, archive=GW13, digest=SHA13):
    snapshot, _ = read_input_archive(archive, digest)
    prior = run_origin(archive, digest)
    evidence = json.loads((directory / "settlement.json").read_bytes())["sources"]
    receipts = {}
    for name, row in evidence.items():
        for field in ("available_at", "captured_at"):
            row[field] = datetime.fromisoformat(row[field])
        receipts[name] = ((directory / f"{name}.json").read_bytes(), CaptureEvidence(**row))
    return evaluate(snapshot, prior, receipts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt_directory", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    if (args.archive is None) != (args.sha256 is None):
        parser.error("--archive and --sha256 must be provided together")
    print(json.dumps(run(args.receipt_directory, args.archive or GW13, args.sha256 or SHA13),
                     sort_keys=True, separators=(",", ":")))
