"""Stage only the locked GW15 pair for a manual evidence publication."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from zipfile import ZipFile

from ops.evidence_packet import files, verify_recovery
from ops.gw15_locked import locked_configuration, run_locked, verify_retained


def verify_public(trial):
    """Check both sealed recommendations and their public FPL receipt inventory."""
    verify_retained(trial)
    config = locked_configuration()
    deadline = datetime.fromisoformat(config["deadline"])
    opening = deadline - timedelta(hours=config["capture_window_hours"])
    with ZipFile(trial / "captures.zip") as archive:
        entries = json.loads(archive.read("manifest.json"))
    base = "https://fantasy.premierleague.com/api/"
    expected = {"raw_bootstrap": "bootstrap-static/", "raw_fixtures": "fixtures/"}
    if not expected.keys() <= entries.keys():
        raise ValueError("Pinned GW15 archive lacks public FPL endpoint receipts")
    for name, entry in entries.items():
        if name in expected:
            source = base + expected[name]
        elif name.startswith("raw_event_") and name.removeprefix("raw_event_").isdigit():
            week = int(name.removeprefix("raw_event_"))
            if not 1 <= week < config["week"]:
                raise ValueError("Invalid prior official event receipt")
            source = f"{base}event/{week}/live/"
        elif name in ("players", "fixtures", "history"):
            source = base
        else:
            raise ValueError(f"Unexpected receipt: {name}")
        received = datetime.fromisoformat(entry["received_at"])
        if entry["source"] != source or not opening <= received < deadline:
            raise ValueError("GW15 requires official receipts within the locked window")
    for variant in ("recommendation", "benchmark"):
        record = json.loads((trial / f"{variant}.json").read_bytes())
        if not opening <= datetime.fromisoformat(record["frozen_at"]) < deadline:
            raise ValueError("GW15 pair was not frozen in the locked window")


def verify_published(ledger):
    trial = ledger / "trials" / "gw15"
    verify_public(trial)
    required = {f"trials/gw15/{name}" for name, _ in files(trial)}
    for receipt in sorted((ledger / "attestations").glob("*.json")):
        values = json.loads(receipt.read_bytes())
        if required <= values["files"].keys():
            run, attempt = receipt.stem.split("-")
            return verify_recovery(ledger, run, attempt, "1480978469")
    raise ValueError("Retained GW15 pair has no independent sandbox publication receipt")


def prepare(ledger, stage):
    """Preserve any existing trial or stage a new one only inside the guard."""
    prior = ledger / "trials" / "gw15"
    if prior.exists():
        verify_published(ledger)
        return "already_retained"
    cfg = locked_configuration()
    deadline = datetime.fromisoformat(cfg["deadline"])
    now = datetime.now(timezone.utc)
    if now >= deadline:
        return "missed_window"
    if now < deadline - timedelta(hours=cfg["capture_window_hours"]):
        return "outside_window"
    destination = stage / "trials" / "gw15"
    destination.parent.mkdir(parents=True)
    run_locked(destination)
    (destination.parent / ".gw15.lock").unlink(missing_ok=True)
    verify_public(destination)
    return "ready_to_anchor"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest="command", required=True)
    stage = operations.add_parser("prepare")
    stage.add_argument("ledger", type=Path)
    stage.add_argument("stage", type=Path)
    verify = operations.add_parser("verify")
    verify.add_argument("trial", type=Path)
    published = operations.add_parser("verify-published")
    published.add_argument("ledger", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        verify_public(args.trial)
    elif args.command == "verify-published":
        print(json.dumps(verify_published(args.ledger), indent=2))
    else:
        print(prepare(args.ledger, args.stage))
