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
