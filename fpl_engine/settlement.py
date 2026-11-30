"""Run one opt-in settlement pass against immutable forecast artifacts."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

from fpl_engine.monitoring import FinalizedAudit, performance_report
from fpl_engine.official import SettlementPending, official_outcomes
from fpl_engine.scoring import Outcome
from fpl_engine.weekly import read_frozen


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def write_outcomes(directory: Path, labels: dict, raw: dict) -> Path:
    receipts = {}
    for name, (data, evidence) in raw.items():
        (directory / f"{name}.json").write_bytes(data)
        receipts[name] = {"source": evidence.source, "sha256": evidence.digest,
                          "received_at": evidence.available_at.isoformat()}
    (directory / "receipts.json").write_bytes(json_bytes(receipts))
    path = directory / "outcomes.json"
    path.write_bytes(json_bytes(labels))
    return path


def fetch_finalized(record, players, attempts):
    for attempt in range(attempts):
        try:
            return official_outcomes(record, players)
        except URLError as error:
            if isinstance(error, HTTPError) and error.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == attempts - 1:
                raise
            sleep(2 ** attempt)


def settle_artifact(artifact: Path, output: Path, attempts: int = 3) -> dict:
    """Settle one archived recommendation; repeat passes reuse verified results."""
    if not 1 <= attempts <= 5:
        raise ValueError("Settlement retry count must be between one and five")
    evidence = json.loads((artifact / "evidence.json").read_bytes())
    digest = evidence["recommendation_sha256"]
    recommendation = artifact / "recommendation.json"
    record = read_frozen(recommendation, digest)
    archive = artifact / "captures.zip"
    if sha256(archive.read_bytes()).hexdigest() != evidence["capture_archive_sha256"]:
        raise ValueError("Capture archive digest mismatch")
    with ZipFile(archive) as package:
        players = package.read("players.json")

    output.mkdir(parents=True, exist_ok=True)
    destination = output / digest
    if not destination.exists():
        try:
            labels, raw = fetch_finalized(record, players, attempts)
        except SettlementPending:
            return {"status": "pending", "season": record["season"], "week": record["week"]}
        with TemporaryDirectory(dir=output) as work:
            prepared = Path(work) / "settlement"
            prepared.mkdir()
            path = write_outcomes(prepared, labels, raw)
            (prepared / "identity.json").write_bytes(json_bytes({
                "recommendation_sha256": digest,
                "outcomes_sha256": sha256(path.read_bytes()).hexdigest(),
            }))
            try:
                prepared.rename(destination)
            except OSError:
                if not destination.is_dir():
                    raise

    binding = json.loads((destination / "identity.json").read_bytes())
    payload = (destination / "outcomes.json").read_bytes()
    if binding != {"recommendation_sha256": digest, "outcomes_sha256": sha256(payload).hexdigest()}:
        raise ValueError("Stored settlement digest mismatch")
    receipts = json.loads((destination / "receipts.json").read_bytes())
    if set(receipts) != {"bootstrap", "event"} or any(
        sha256((destination / f"{name}.json").read_bytes()).hexdigest() != receipt["sha256"]
        for name, receipt in receipts.items()
    ):
        raise ValueError("Stored official receipt digest mismatch")
    labels = json.loads(payload)
    if (labels["season"], labels["week"]) != (record["season"], record["week"]):
        raise ValueError("Stored settlement belongs to a different gameweek")
    finalized_at = datetime.fromisoformat(labels["finalized_at"])
    outcomes = {row["player_id"]: Outcome(row["position"], row["points"], row["appeared"])
                for row in labels["players"]}
    report = performance_report(
        (FinalizedAudit(recommendation, digest, finalized_at, outcomes),), datetime.now(timezone.utc),
    )
    return {"status": "settled", "location": str(destination), "report": report}
