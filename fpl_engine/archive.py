"""Package previously frozen plans for independent settlement."""

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from fpl_engine.forecast import before_deadline
from fpl_engine.settlement import archived_snapshot, json_bytes
from fpl_engine.weekly import read_frozen


def seal_archive(source: Path, destination: Path, recommendation_digest: str,
                 benchmark_digest: str | None = None) -> dict:
    """Verify a plan directory against previously retained recommendation digests."""
    if destination.exists():
        raise FileExistsError(destination)
    digests = {"recommendation": recommendation_digest}
    if benchmark_digest is not None:
        digests["benchmark"] = benchmark_digest
    records = {
        variant: read_frozen(source / f"{variant}.json", digest)
        for variant, digest in digests.items()
    }
    if any(not before_deadline(datetime.fromisoformat(record["frozen_at"]),
                               datetime.fromisoformat(record["deadline"]))
           for record in records.values()):
        raise ValueError("Archive requires a predeadline frozen recommendation")
    recommendation = records["recommendation"]
    if "benchmark" in records:
        benchmark = records["benchmark"]
        keys = ("season", "week", "deadline", "input_digests")
        if any(recommendation[key] != benchmark[key] for key in keys):
            raise ValueError("Paired artifacts must share the same origin and inputs")
        if benchmark.get("policy") in {"matched_hold", "matched_lag"} and (
            not recommendation.get("initial_state_sha256")
            or recommendation["initial_state_sha256"] != benchmark.get("initial_state_sha256")
        ):
            raise ValueError("Matched pair must share the same initial state")
    captures = source / "captures"
    manifest_bytes = (captures / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    with TemporaryDirectory(dir=destination.parent) as work:
        stage = Path(work) / "archive"
        stage.mkdir()
        for variant in digests:
            (stage / f"{variant}.json").write_bytes((source / f"{variant}.json").read_bytes())
        archive = stage / "captures.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as package:
            package.writestr("manifest.json", manifest_bytes)
            for name in sorted(manifest):
                if not name.isidentifier() or name == "manifest":
                    raise ValueError("Invalid capture receipt name")
                package.writestr(f"{name}.json", (captures / f"{name}.json").read_bytes())
        evidence = {f"{variant}_sha256": digest for variant, digest in digests.items()}
        evidence["capture_archive_sha256"] = sha256(archive.read_bytes()).hexdigest()
        (stage / "evidence.json").write_bytes(json_bytes(evidence))
        for variant in digests:
            archived_snapshot(stage, variant)
        if destination.exists():
            raise FileExistsError(destination)
        stage.rename(destination)
    return evidence
