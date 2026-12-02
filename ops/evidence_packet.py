"""Bind immutable public evidence bytes to a provider-issued Actions timestamp."""

import argparse
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from fpl_engine.settlement import archived_snapshot, json_bytes


def files(root):
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Evidence must contain regular files only")
        if path.is_file():
            yield path.relative_to(root).as_posix(), path


def pack(root, output):
    if output.exists():
        raise FileExistsError(output)
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for name, path in files(root):
            archive.write(path, name)


def attest(packet, delivery, metadata, expected_run, expected_repository, attempt, stage):
    """Verify GitHub's independently dated outer artifact and exact packed bytes."""
    response = metadata.read_bytes()
    normalized = response.replace(b"\r\n", b"\n")
    headers, body = normalized.split(b"\n\n", 1)
    status, *fields = headers.splitlines()
    dates = [line.split(b":", 1)[1].strip().decode("ascii") for line in fields
             if line.lower().startswith(b"date:")]
    if not status.startswith(b"HTTP/") or status.split()[1:2] != [b"200"] or len(dates) != 1:
        raise ValueError("Expected a successful GitHub metadata response with one HTTP Date")
    observed = parsedate_to_datetime(dates[0])
    if observed.utcoffset() is None:
        raise ValueError("Provider response timestamp needs an explicit timezone")
    data = json.loads(body)
    run = data["workflow_run"]
    raw = delivery.read_bytes()
    digest = sha256(raw).hexdigest()
    if (str(run["id"]) != str(expected_run) or str(run["repository_id"]) != str(expected_repository)
            or data["name"] != f"fpl-public-evidence-{expected_run}-{attempt}"
            or data["digest"] != f"sha256:{digest}"):
        raise ValueError("Provider artifact identity or digest mismatch")
    with ZipFile(BytesIO(raw)) as archive:
        if archive.namelist() != [packet.name] or archive.read(packet.name) != packet.read_bytes():
            raise ValueError("Provider artifact does not contain the exact evidence packet")
    with ZipFile(packet) as inner:
        expected = dict(files(stage))
        if len(inner.namelist()) != len(expected) or set(inner.namelist()) != set(expected):
            raise ValueError("Staged evidence differs from timestamped packet")
        if any(inner.read(name) != path.read_bytes() for name, path in expected.items()):
            raise ValueError("Staged evidence bytes differ from timestamped packet")
    created = datetime.fromisoformat(data["created_at"])
    if created.utcoffset() is None or observed < created:
        raise ValueError("Provider timestamp needs an explicit timezone")
    trials = sorted((stage / "trials").glob("*"))
    for trial in trials:
        for variant in ("recommendation", "benchmark"):
            record, _, _ = archived_snapshot(trial, variant)
            if not datetime.fromisoformat(record["frozen_at"]) <= created <= observed < datetime.fromisoformat(record["deadline"]):
                raise ValueError("Independent timestamp falls outside the forecast evidence window")
    for entry in sorted((stage / "ownership").glob("*/*.json")):
        if entry.name == "registration.json":
            start_key, end_key = "registered_at", "first_deadline"
        elif entry.name.startswith("round-"):
            start_key, end_key = "frozen_at", "deadline"
        else:
            raise ValueError("Unknown ownership evidence artifact")
        value = json.loads(entry.read_bytes())
        start, end = (datetime.fromisoformat(value[key]) for key in (start_key, end_key))
        if not start <= created <= observed < end:
            raise ValueError("Independent timestamp falls outside the ownership evidence window")
    attestations = stage / "attestations"
    attestations.mkdir(exist_ok=True)
    stem = f"{expected_run}-{attempt}"
    path = attestations / f"{stem}.json"
    file_digests = {name: sha256(member.read_bytes()).hexdigest() for name, member in files(stage)}
    with path.open("xb") as handle:
        handle.write(json_bytes({
            "provider": "GitHub Actions", "artifact_id": data["id"], "run_id": run["id"],
            "repository_id": run["repository_id"], "created_at": data["created_at"],
            "observed_at": observed.isoformat(),
            "artifact_sha256": digest, "packet_sha256": sha256(packet.read_bytes()).hexdigest(),
            "files": file_digests,
        }))
    # Retain the relevant provider status/date/body and discard unrelated headers.
    provider = status + b"\nDate: " + dates[0].encode("ascii") + b"\n\n" + body
    for suffix, content in (("delivery.zip", raw), ("provider.http", provider)):
        with (attestations / f"{stem}-{suffix}").open("xb") as handle:
            handle.write(content)


def verify_recovery(ledger, run_id, attempt, repository_id):
    """Rebuild a verified packet from a fresh ledger checkout without GitHub APIs."""
    if not all(value.isascii() and value.isdecimal() for value in (run_id, attempt, repository_id)):
        raise ValueError("Recovery requires numeric GitHub identity")
    stem = f"{run_id}-{attempt}"
    base = ledger / "attestations"
    saved = base / f"{stem}.json"
    metadata = base / f"{stem}-provider.http"
    delivery = base / f"{stem}-delivery.zip"
    receipt = json.loads(saved.read_bytes())
    with TemporaryDirectory() as directory:
        root = Path(directory)
        stage = root / "stage"
        stage.mkdir()
        for name, digest in receipt["files"].items():
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or not member.parts:
                raise ValueError("Unsafe packet path")
            raw = (ledger / member).read_bytes()
            if sha256(raw).hexdigest() != digest:
                raise ValueError(f"Recovered evidence digest mismatch: {name}")
            target = stage / member
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        packet = root / "evidence-packet.zip"
        with ZipFile(delivery) as archive:
            packet.write_bytes(archive.read(packet.name))
        attest(packet, delivery, metadata, run_id, repository_id, attempt, stage)
        if (stage / "attestations" / saved.name).read_bytes() != saved.read_bytes():
            raise ValueError("Rebuilt provider attestation does not match the retained receipt")
    return receipt


def append(stage, ledger):
    """Preflight immutable paths before adding only new public evidence."""
    entries = list(files(stage))
    for name, path in entries:
        target = ledger / name
        if any(parent.is_symlink() for parent in (target, *target.parents) if parent != ledger.parent):
            raise ValueError("Evidence ledger must not contain symlinks")
        if target.exists() and (not target.is_file() or target.read_bytes() != path.read_bytes()):
            raise ValueError(f"Conflicting immutable evidence: {name}")
    for name, path in entries:
        target = ledger / name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle, path.open("rb") as source:
                shutil.copyfileobj(source, handle)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    for command, arguments in (
        ("pack", ("stage", "output")),
        ("attest", ("packet", "delivery", "metadata", "expected_run", "expected_repository", "attempt", "stage")),
        ("append", ("stage", "ledger")),
        ("verify-recovery", ("ledger", "expected_run", "attempt", "expected_repository")),
    ):
        child = sub.add_parser(command)
        for argument in arguments:
            child.add_argument(argument, type=str if argument.startswith("expected_") or argument == "attempt" else Path)
    args = vars(parser.parse_args())
    operation = args.pop("operation")
    if operation == "pack":
        pack(args["stage"], args["output"])
    elif operation == "attest":
        attest(**args)
    elif operation == "append":
        append(**args)
    else:
        print(json.dumps(verify_recovery(args["ledger"], args["expected_run"], args["attempt"],
                                         args["expected_repository"]), indent=2))
