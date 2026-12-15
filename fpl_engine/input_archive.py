"""Collect official predeadline receipts without creating a forecast."""

from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from fpl_engine.forecast import before_deadline
from fpl_engine.official import OfficialFeed
from fpl_engine.snapshots import CaptureEvidence, load_deadline


def verify_receipt(name, body, evidence, deadline):
    if (not name.isidentifier() or name == "manifest"
            or sha256(body).hexdigest() != evidence.digest
            or not before_deadline(evidence.captured_at, deadline)
            or not before_deadline(evidence.available_at, deadline)
            or evidence.available_at < evidence.captured_at):
        raise ValueError("Source receipt integrity or deadline check failed")


def capture_inputs(path: Path, *, season, week, deadline, history_weeks=5):
    """Publish one independently retainable source bundle for the official next event."""
    if path.exists():
        raise FileExistsError(path)
    captures = OfficialFeed(history_weeks, require_next=True).capture(season, week, deadline)
    return _write_inputs(path, season, week, deadline, captures)


def capture_research_history(path: Path, *, season, week, deadline):
    """Explicit source-only research entry point with a dedicated six-hour gate."""
    from datetime import timedelta

    if path.exists():
        raise FileExistsError(path)
    now = datetime.now(timezone.utc)
    if not before_deadline(now, deadline) or now < deadline - timedelta(hours=6):
        raise ValueError("Outside research history capture window")
    receipts = OfficialFeed(12, require_next=True, research_history=True).capture(season, week, deadline)
    return _write_inputs(path, season, week, deadline, receipts)


def _write_inputs(path, season, week, deadline, captures):
    load_deadline(season=season, week=week, deadline=deadline,
                  **{name: captures[name] for name in ("players", "fixtures", "history")})
    manifest = {"season": season, "week": week, "deadline": deadline.isoformat(), "receipts": {}}
    with TemporaryDirectory(dir=path.parent) as work:
        bundle = Path(work) / "inputs.zip"
        with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as package:
            for name, (body, evidence) in sorted(captures.items()):
                verify_receipt(name, body, evidence, deadline)
                receipt = asdict(evidence)
                for field in ("captured_at", "available_at"):
                    receipt[field] = receipt[field].isoformat()
                manifest["receipts"][name] = receipt
                package.writestr(f"{name}.json", body)
            package.writestr("manifest.json", json.dumps(manifest, indent=2, sort_keys=True))
        digest = sha256(bundle.read_bytes()).hexdigest()
        if not before_deadline(datetime.now(timezone.utc), deadline):
            raise ValueError("Source bundle deadline has passed")
        os.link(bundle, path)
    return {"path": str(path), "sha256": digest, "receipts": len(captures)}


def read_input_archive(path: Path, trusted_digest: str):
    """Verify a retained source bundle and reconstruct its deadline snapshot."""
    contents = path.read_bytes()
    if sha256(contents).hexdigest() != trusted_digest:
        raise ValueError("Input archive digest mismatch")
    with ZipFile(BytesIO(contents)) as package:
        manifest = json.loads(package.read("manifest.json"))
        deadline = datetime.fromisoformat(manifest["deadline"])
        captures = {}
        for name, receipt in manifest["receipts"].items():
            if not name.isidentifier() or name == "manifest":
                raise ValueError("Invalid source receipt name")
            body = package.read(f"{name}.json")
            for field in ("captured_at", "available_at"):
                receipt[field] = datetime.fromisoformat(receipt[field])
            evidence = CaptureEvidence(**receipt)
            verify_receipt(name, body, evidence, deadline)
            captures[name] = body, evidence
    snapshot = load_deadline(season=manifest["season"], week=manifest["week"], deadline=deadline,
                             **{name: captures[name] for name in ("players", "fixtures", "history")})
    return snapshot, captures


def capture_next_inputs(directory: Path, *, window_hours=6, history_weeks=5):
    """Scheduler entry point for one source-only bundle per official deadline."""
    from datetime import timedelta
    from urllib.request import build_opener

    from fpl_engine.live import NoRedirect
    from fpl_engine.official import read_public

    if type(window_hours) is not int or not 1 <= window_hours <= 24:
        raise ValueError("Source capture window must be an integer from 1 to 24 hours")
    if not directory.is_dir():
        raise ValueError("Source capture directory must already exist")
    raw, _ = read_public(build_opener(NoRedirect()), "bootstrap-static/")
    events = json.loads(raw)["events"]
    current = [event for event in events if event["is_next"]]
    if not current:
        return {"status": "no_next_event"}
    if len(current) != 1 or current[0]["finished"] or current[0]["data_checked"]:
        raise ValueError("Official next-event state is inconsistent")
    event, = current
    week = event["id"]
    opener, = [row for row in events if row["id"] == 1]
    start = datetime.fromisoformat(opener["deadline_time"]).year
    season = f"{start}-{(start + 1) % 100:02d}"
    deadline = datetime.fromisoformat(event["deadline_time"])
    now = datetime.now(timezone.utc)
    if not before_deadline(now, deadline) or now < deadline - timedelta(hours=window_hours):
        return {"status": "outside_window", "season": season, "week": week, "deadline": deadline.isoformat()}

    timestamp = deadline.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{season}-gw{week}-{timestamp}.zip"
    try:
        bundle = capture_inputs(path, season=season, week=week, deadline=deadline, history_weeks=history_weeks)
    except FileExistsError:
        digest = sha256(path.read_bytes()).hexdigest()
        snapshot, captures = read_input_archive(path, digest)
        if (snapshot.season, snapshot.week, snapshot.deadline) != (season, week, deadline):
            raise ValueError("Existing source bundle belongs to a different origin")
        return {"status": "already_captured", "path": str(path), "sha256": digest, "receipts": len(captures)}
    return {"status": "captured", **bundle}
