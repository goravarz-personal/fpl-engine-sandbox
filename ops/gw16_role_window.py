"""Stage the authorized GW16 public role-window pair on its pinned engine."""

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import build_opener
from zipfile import ZipFile

from research.tools.weekly_origin_readiness import calendar_check, report, role_window_preview

ROOT = Path(__file__).resolve().parents[1]
AUTH = ROOT / "experiments/protocols/gw16-owner-authorization.json"
TEMPLATE = "experiments/protocols/gw15-matched-club-games.json"
RULES = "configs/official-2026-27.json"
TRIAL = "role-window-gw16"
REPOSITORY_ID = "1480978469"
ENGINE = "b59466e87a5ee049f53476b7008bdf137719129b"


def authorization():
    settings = json.loads(AUTH.read_bytes())
    if (settings["authorized"] is not True
            or (settings["season"], settings["week"], settings["opening"],
                settings["deadline"], settings["model_revision"]) != (
                "2026-27", 16, "2026-12-19T05:00:00+00:00",
                "2026-12-19T11:00:00+00:00", ENGINE)):
        raise ValueError("GW16 authorization does not match the pinned origin")
    return settings


def gate(now, owner):
    opening = datetime.fromisoformat(owner["opening"])
    deadline = datetime.fromisoformat(owner["deadline"])
    if not opening <= now < deadline:
        return "outside_authorized_window"
    if now >= deadline - timedelta(minutes=30):
        return "insufficient_publication_time"
    return "open"


def engine_config(directory, owner):
    from fpl_engine.settlement import json_bytes

    archive = subprocess.check_output(["git", "archive", ENGINE, "fpl_engine",
                                      "ops/run_guarded_plan.py", TEMPLATE, RULES], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(directory, filter="data")
    status = {"upcoming_week": owner["week"], "official_deadline": owner["deadline"]}
    config = role_window_preview(status, json.loads((directory / TEMPLATE).read_bytes()),
                                 directory / RULES, ENGINE)
    path = directory / "authorized-role-window.json"
    config["rules_file"] = RULES
    path.write_bytes(json_bytes(config))
    return path


def verify_calendar(raw, received, fixtures, fixtures_at, settings):
    status = report(raw, sha256(raw).hexdigest(), received)
    clubs = {r["id"] for r in json.loads(raw)["teams"]}
    schedule = calendar_check(status, fixtures, sha256(fixtures).hexdigest(), fixtures_at, clubs)
    if ((status["upcoming_week"], status["official_deadline"]) != (settings["week"], settings["deadline"])
            or not schedule["complete_single_fixture_slate"]):
        raise ValueError("GW16 deadline or single-fixture eligibility changed")


def verify_pair(trial, owner):
    from fpl_engine.official import API
    from fpl_engine.settlement import archived_snapshot

    opening = datetime.fromisoformat(owner["opening"])
    deadline = datetime.fromisoformat(owner["deadline"])
    with ZipFile(trial / "captures.zip") as archive:
        manifest = json.loads(archive.read("manifest.json"))
        raw = archive.read("raw_bootstrap.json")
        fixtures = archive.read("raw_fixtures.json")
    for key, row in manifest.items():
        if key in ("players", "fixtures", "history"):
            endpoint = API
        elif key == "raw_bootstrap":
            endpoint = API + "bootstrap-static/"
        elif key == "raw_fixtures":
            endpoint = API + "fixtures/"
        elif key.startswith("raw_event_") and key[10:].isdigit() and 8 <= int(key[10:]) < 16:
            endpoint = API + f"event/{int(key[10:])}/live/"
        else:
            raise ValueError("Unexpected GW16 receipt")
        if row["source"] != endpoint or not opening <= datetime.fromisoformat(row["received_at"]) < deadline:
            raise ValueError("GW16 receipt is outside the authorized source or window")
    verify_calendar(raw, datetime.fromisoformat(manifest["raw_bootstrap"]["received_at"]),
                    fixtures, datetime.fromisoformat(manifest["raw_fixtures"]["received_at"]), owner)
    records = []
    for variant, form in (("recommendation", "role_windows"), ("benchmark", "recent_five")):
        record, _, _ = archived_snapshot(trial, variant)
        if (any(record[field] != owner[field] for field in ("season", "week", "deadline", "model_revision"))
                or not opening <= datetime.fromisoformat(record["frozen_at"]) < deadline
                or record["forecasting_settings"]["gameweek_form"] != form
                or set(record["player_forecasts"]) != {str(p["id"]) for p in json.loads(raw)["elements"]}
                or record["hit_points"] != 0 or record["chip"] is not None
                or len(record["incoming"]) > 1):
            raise ValueError("GW16 frozen pair does not match the authorized role-window comparison")
        records.append(record)
    if records[0]["initial_state_sha256"] != records[1]["initial_state_sha256"]:
        raise ValueError("GW16 policies do not share the hypothetical starting resources")
    return records


def verify_published(ledger):
    from ops.evidence_packet import files, verify_recovery

    trial = ledger / "trials" / TRIAL
    verify_pair(trial, authorization())
    expected = {f"trials/{TRIAL}/{name}" for name, _ in files(trial)}
    for receipt in sorted((ledger / "attestations").glob("*.json")):
        proof = json.loads(receipt.read_bytes())
        if expected <= proof["files"].keys():
            run, attempt = receipt.stem.split("-")
            return verify_recovery(ledger, run, attempt, REPOSITORY_ID)
    raise ValueError("GW16 trial lacks a valid independent publication receipt")


def prepare(ledger, stage):
    owner = authorization()
    if (ledger / "trials" / TRIAL).exists():
        verify_published(ledger)
        return "already_retained"
    status = gate(datetime.now(timezone.utc), owner)
    if status != "open":
        return status
    from fpl_engine.live import NoRedirect
    from fpl_engine.official import read_public

    client = build_opener(NoRedirect())
    bootstrap, bootstrap_receipt = read_public(client, "bootstrap-static/")
    fixtures, fixture_receipt = read_public(client, "fixtures/")
    verify_calendar(bootstrap, bootstrap_receipt.available_at, fixtures, fixture_receipt.available_at, owner)
    destination = (stage / "trials" / TRIAL).resolve()
    destination.parent.mkdir(parents=True)
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        config = engine_config(root, owner)
        subprocess.run([sys.executable, "-m", "ops.run_guarded_plan",
                        str(config), str(destination), "--paired"], cwd=root, check=True, stdout=sys.stderr)
    destination.with_name(f".{TRIAL}.lock").unlink(missing_ok=True)
    verify_pair(destination, owner)
    return "ready_to_anchor"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate")
    stage = commands.add_parser("prepare")
    stage.add_argument("ledger", type=Path)
    stage.add_argument("stage", type=Path)
    check = commands.add_parser("verify-published")
    check.add_argument("ledger", type=Path)
    args = parser.parse_args()
    if args.command == "gate":
        print(gate(datetime.now(timezone.utc), authorization()))
    elif args.command == "prepare":
        print(prepare(args.ledger, args.stage))
    else:
        print(json.dumps(verify_published(args.ledger), sort_keys=True))
