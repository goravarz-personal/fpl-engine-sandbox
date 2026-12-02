"""Run one opt-in settlement pass against immutable forecast artifacts."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
from zipfile import BadZipFile, ZipFile

from fpl_engine.monitoring import FinalizedAudit, performance_report
from fpl_engine.official import (
    SettlementPending, check_finalized_event, official_outcomes, outcomes_from_receipt,
)
from fpl_engine.scoring import Outcome
from fpl_engine.snapshots import CaptureEvidence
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


def verified_outcome_receipts(directory: Path):
    manifest = json.loads((directory / "receipts.json").read_bytes())
    if set(manifest) != {"bootstrap", "event"}:
        raise ValueError("Stored official receipt digest mismatch")
    raw = {}
    for name, receipt in manifest.items():
        payload = (directory / f"{name}.json").read_bytes()
        digest = sha256(payload).hexdigest()
        if digest != receipt["sha256"]:
            raise ValueError("Stored official receipt digest mismatch")
        received = datetime.fromisoformat(receipt["received_at"])
        raw[name] = payload, CaptureEvidence(
            receipt["source"], digest, digest, received, received, "Retained settlement receipt",
        )
    return raw


def settle_artifact(artifact: Path, output: Path, attempts: int = 3, *,
                    variant: str = "recommendation", shared_receipts: Path | None = None) -> dict:
    """Settle one archived recommendation; repeat passes reuse verified results."""
    if not 1 <= attempts <= 5:
        raise ValueError("Settlement retry count must be between one and five")
    if variant not in {"recommendation", "benchmark"}:
        raise ValueError("Unknown settlement variant")
    evidence = json.loads((artifact / "evidence.json").read_bytes())
    digest = evidence[f"{variant}_sha256"]
    recommendation = artifact / f"{variant}.json"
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
            if shared_receipts is None:
                labels, raw = fetch_finalized(record, players, attempts)
            else:
                raw = verified_outcome_receipts(shared_receipts)
                check_finalized_event(record, raw["bootstrap"][0])
                labels = outcomes_from_receipt(record, players, raw["event"])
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
    receipts = verified_outcome_receipts(destination)
    labels = json.loads(payload)
    if (labels["season"], labels["week"]) != (record["season"], record["week"]):
        raise ValueError("Stored settlement belongs to a different gameweek")
    finalized_at = datetime.fromisoformat(labels["finalized_at"])
    outcomes = {row["player_id"]: Outcome(row["position"], row["points"], row["appeared"])
                for row in labels["players"]}
    report = performance_report(
        (FinalizedAudit(recommendation, digest, finalized_at, outcomes),), datetime.now(timezone.utc),
    )
    return {"status": "settled", "location": str(destination), "report": report,
            "event_sha256": receipts["event"][1].digest}



def matched_player_calibration(candidate, baseline, labels):
    """Evaluate the same observed players for both frozen models."""
    from math import sqrt
    from statistics import mean

    if candidate.keys() != baseline.keys():
        raise ValueError("Paired player forecasts must have the same universe")
    pairs = [
        (row, candidate[str(row["player_id"])], baseline[str(row["player_id"])])
        for row in labels if str(row["player_id"]) in candidate
        and candidate[str(row["player_id"])] is not None
        and baseline[str(row["player_id"])] is not None
    ]

    def summarize(rows):
        metrics = {}
        for index, name in ((1, "recommendation"), (2, "benchmark")):
            errors = [entry[index] - entry[0]["points"] for entry in rows]
            metrics[name] = {
                "mae": mean(map(abs, errors)) if errors else None,
                "rmse": sqrt(mean(error ** 2 for error in errors)) if errors else None,
                "mean_error": mean(errors) if errors else None,
            }
        return {"players": len(rows), **metrics}

    return {
        "eligible": len(candidate),
        "overall": summarize(pairs),
        "by_position": {
            role: summarize([entry for entry in pairs if entry[0]["position"] == role])
            for role in ("GK", "DEF", "MID", "FWD")
        },
        "actual_seven_plus": summarize([entry for entry in pairs if entry[0]["points"] >= 7]),
    }


def paired_decisions(candidate, benchmark):
    """Describe differences visible in the original frozen decisions."""
    keys = ("incoming", "outgoing", "starters", "bench", "captain", "vice", "chip", "hit_points")
    changed = [
        key for key in keys
        if (set(candidate[key]) != set(benchmark[key]) if key in {"incoming", "outgoing", "starters"}
            else candidate[key] != benchmark[key])
    ]
    return {"changed": changed, "identical": not changed,
            "shared_starting_state": bool(candidate.get("initial_state_sha256"))
            and candidate.get("initial_state_sha256") == benchmark.get("initial_state_sha256")}


def settle_pair(artifact: Path, output: Path, attempts: int = 3) -> dict:
    """Audit paired policies only when their frozen inputs and event receipts match."""
    evidence = json.loads((artifact / "evidence.json").read_bytes())
    forecast = read_frozen(artifact / "recommendation.json", evidence["recommendation_sha256"])
    baseline = read_frozen(artifact / "benchmark.json", evidence["benchmark_sha256"])
    if any(forecast[key] != baseline[key] for key in ("season", "week", "deadline", "input_digests")):
        raise ValueError("Forecast and benchmark must share identity and source captures")
    if baseline.get("policy") in {"matched_hold", "matched_lag"} and (
        not forecast.get("initial_state_sha256")
        or forecast["initial_state_sha256"] != baseline.get("initial_state_sha256")
    ):
        raise ValueError("Matched benchmark does not bind the same initial state")
    candidate = settle_artifact(artifact, output, attempts)
    if candidate["status"] == "pending":
        return candidate
    benchmark = settle_artifact(
        artifact, output, attempts, variant="benchmark", shared_receipts=Path(candidate["location"]),
    )
    if benchmark["status"] == "pending":
        return benchmark
    if candidate["event_sha256"] != benchmark["event_sha256"]:
        raise ValueError("Policy comparison requires identical finalized event receipts")
    result = {
        "status": "settled", "recommendation": candidate, "benchmark": benchmark,
        "decisions": paired_decisions(forecast, baseline),
        "net_points_delta": candidate["report"]["net_points"] - benchmark["report"]["net_points"],
    }
    if "gross_points" in candidate["report"] and "gross_points" in benchmark["report"]:
        result["score_component_deltas"] = {
            name: candidate["report"][name] - benchmark["report"][name]
            for name in ("gross_points", "hit_points", "captain_bonus",
                         "substitution_points_delta", "bench_boost_points")
        }
    if "player_forecasts" in forecast and "player_forecasts" in baseline:
        labels = json.loads((Path(candidate["location"]) / "outcomes.json").read_bytes())
        result["calibration"] = matched_player_calibration(
            forecast["player_forecasts"], baseline["player_forecasts"], labels["players"],
        )
    return result


def archived_snapshot(artifact: Path, variant: str = "recommendation"):
    """Load one frozen recommendation and verify its complete receipt chain."""
    from collections import Counter

    from fpl_engine.snapshots import CaptureEvidence, load_deadline

    if variant not in {"recommendation", "benchmark"}:
        raise ValueError("Unknown artifact variant")
    evidence = json.loads((artifact / "evidence.json").read_bytes())
    digest = evidence[f"{variant}_sha256"]
    record = read_frozen(artifact / f"{variant}.json", digest)
    archive = artifact / "captures.zip"
    if sha256(archive.read_bytes()).hexdigest() != evidence["capture_archive_sha256"]:
        raise ValueError("Capture archive digest mismatch")
    with ZipFile(archive) as package:
        manifest = json.loads(package.read("manifest.json"))
        if Counter(record["input_digests"]) != Counter(item["sha256"] for item in manifest.values()):
            raise ValueError("Forecast does not bind every capture receipt")
        captures = {}
        for name, entry in manifest.items():
            payload = package.read(f"{name}.json")
            if sha256(payload).hexdigest() != entry["sha256"]:
                raise ValueError("Capture receipt digest mismatch")
            time = datetime.fromisoformat(entry["received_at"])
            if time > datetime.fromisoformat(record["frozen_at"]):
                raise ValueError("Capture was received after forecast was frozen")
            captures[name] = payload, CaptureEvidence(
                entry["source"], entry["sha256"], entry["sha256"], time, time,
                "Retained prospective receipt",
            )
    snapshot = load_deadline(
        season=record["season"], week=record["week"], deadline=datetime.fromisoformat(record["deadline"]),
        **{key: captures[key] for key in ("players", "fixtures", "history")},
    )
    return record, digest, snapshot


def simulate_artifact(artifact: Path, draws: int, seed: int) -> dict:
    """Evaluate fixed artifact policies without making network requests."""
    from fpl_engine.simulation import score_policy_draws

    evidence = json.loads((artifact / "evidence.json").read_bytes())
    variants = ["recommendation", "benchmark"] if "benchmark_sha256" in evidence else ["recommendation"]
    scores = {}
    for variant in variants:
        record, _, snapshot = archived_snapshot(artifact, variant)
        scores[variant] = score_policy_draws(snapshot, record, draws=draws, seed=seed)
    return scores


def settle_archives(root: Path, output: Path, attempts: int = 3) -> dict:
    """Discover sealed archives and settle each using its retained policy structure."""
    if not root.is_dir():
        raise ValueError("Settlement archive root must be a directory")
    if not 1 <= attempts <= 5:
        raise ValueError("Settlement retry count must be between one and five")
    results = {}
    for artifact in sorted(root.iterdir()):
        manifest = artifact / "evidence.json"
        if not artifact.is_dir() or not manifest.is_file():
            continue
        try:
            evidence = json.loads(manifest.read_bytes())
            runner = settle_pair if "benchmark_sha256" in evidence else settle_artifact
            results[artifact.name] = runner(artifact, output, attempts)
        except (ValueError, KeyError, OSError, TypeError, BadZipFile) as error:
            results[artifact.name] = {"status": "error", "reason": str(error)}
    return {"archives": results, "errors": sum(row["status"] == "error" for row in results.values())}
