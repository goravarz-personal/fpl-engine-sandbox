"""Offline construction and verification of a full research forecast packet."""

import argparse
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fpl_engine.forecast import before_deadline
from research.tools.outfield_decision_sensitivity import run

MEMBERS = {"manifest.json", "inputs.zip", "forecasts.json", "resources.json", "rules.json"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def build(source, digest, resources, profile, revision, *, example=False):
    """Build deterministic research evidence from an independently supplied source digest."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Expected an exact Git revision")
    result = run(common_tail=True, full_vectors=True, source=source, digest=digest,
                 settings=resources, profile=profile)
    content = {"inputs.zip": source.read_bytes(), "forecasts.json": canonical(result),
               "resources.json": canonical(resources), "rules.json": canonical(profile)}
    content["manifest.json"] = canonical({
        "schema": 2, "authorization": "rehearsal_only" if example else "requires_separate_trial_approval",
        "revision": revision, "season": result["season"], "week": result["week"],
        "deadline": result["deadline"], "sha256": {name: sha256(data).hexdigest()
                                                    for name, data in content.items()},
    })
    handle = BytesIO()
    with ZipFile(handle, "w") as archive:
        for name, data in sorted(content.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return handle.getvalue()


def verify(packet):
    with ZipFile(BytesIO(packet)) as archive:
        names = archive.namelist()
        if len(names) != len(MEMBERS) or set(names) != MEMBERS:
            raise ValueError("Unexpected full-forecast packet members")
        manifest = json.loads(archive.read("manifest.json"))
        digests = manifest["sha256"]
        if set(digests) != MEMBERS - {"manifest.json"} or any(
            sha256(archive.read(name)).hexdigest() != digest for name, digest in digests.items()
        ):
            raise ValueError("Full-forecast packet digest mismatch")
        vectors = json.loads(archive.read("forecasts.json"))
        if (vectors["deadline"], vectors["season"], vectors["week"], vectors["source_sha256"]) != (
            manifest["deadline"], manifest["season"], manifest["week"], digests["inputs.zip"]
        ):
            raise ValueError("Research packet origin does not match")
        universe = {str(row["player_id"]) for row in vectors["candidate_pool"]}
        if (not universe or len(universe) != len(vectors["candidate_pool"]) or not vectors["full_vectors"]
                or any(set(values) != universe or any(len(row) != 5 for row in values.values())
                       for values in vectors["full_vectors"].values())):
            raise ValueError("Every forecast vector must cover the same candidate universe")
        if manifest["schema"] == 2:
            fixture_slots = vectors.get("fixture_vectors", {})
            if set(fixture_slots) != universe or any(
                [slot["week"] for slot in slots] != list(range(manifest["week"], manifest["week"] + 5))
                for slots in fixture_slots.values()
            ):
                raise ValueError("Fixture slots must align with every candidate's forecast horizon")
    return manifest


def verify_provider(packet, delivery, provider_response, *, repository, run, artifact_name):
    """Verify retained authenticated provider evidence, never a local clock assertion."""
    manifest = verify(packet)
    if manifest["authorization"] != "requires_separate_trial_approval":
        raise ValueError("A rehearsal cannot qualify as a prospective packet")
    head, payload = provider_response.replace(b"\r\n", b"\n").split(b"\n\n", 1)
    status, *headers = head.splitlines()
    dates = [line.split(b":", 1)[1].strip().decode("ascii") for line in headers
             if line.lower().startswith(b"date:")]
    if status.split()[1:2] != [b"200"] or len(dates) != 1:
        raise ValueError("Expected a successful provider metadata receipt")
    observed = parsedate_to_datetime(dates[0])
    metadata = json.loads(payload)
    origin = metadata["workflow_run"]
    digest = sha256(delivery).hexdigest()
    if (str(origin["repository_id"]) != str(repository) or str(origin["id"]) != str(run)
            or metadata["name"] != artifact_name or metadata["digest"] != f"sha256:{digest}"
            or origin.get("head_sha") != manifest["revision"]):
        raise ValueError("Provider artifact identity, revision or digest mismatch")
    with ZipFile(BytesIO(delivery)) as archive:
        if len(archive.namelist()) != 1 or archive.read(archive.namelist()[0]) != packet:
            raise ValueError("Provider archive does not bind the forecast packet")
    created = datetime.fromisoformat(metadata["created_at"])
    deadline = datetime.fromisoformat(manifest["deadline"])
    if not before_deadline(observed, deadline) or created.utcoffset() is None or created > observed:
        raise ValueError("Provider timestamp must precede the forecast deadline")
    if manifest["schema"] not in (1, 2):
        raise ValueError("Unsupported forecast packet schema")
    # Bind every input's availability to the external publication timestamp.
    with ZipFile(BytesIO(packet)) as wrapped, ZipFile(BytesIO(wrapped.read("inputs.zip"))) as inputs:
        input_manifest = json.loads(inputs.read("manifest.json"))
        if any(datetime.fromisoformat(receipt["available_at"]) > created
               for receipt in input_manifest["receipts"].values()):
            raise ValueError("Source receipt cannot postdate provider publication")
    return {"provider_artifact_sha256": digest, "packet_sha256": sha256(packet).hexdigest(),
            "created_at": created.isoformat(), "observed_at": observed.isoformat()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("source_digest")
    parser.add_argument("resources", type=Path)
    parser.add_argument("rules", type=Path)
    parser.add_argument("revision")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    # This executable only makes rehearsals. An authorized future workflow
    # must supply its own reservation gate and provider acquisition.
    if args.destination.exists():
        raise FileExistsError(args.destination)
    raw = build(args.archive, args.source_digest, json.loads(args.resources.read_bytes()),
                json.loads(args.rules.read_bytes()), args.revision, example=True)
    verify(raw)
    with open(args.destination, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
        handle.write(raw)
    print(sha256(raw).hexdigest())
