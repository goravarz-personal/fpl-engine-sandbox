"""Compare properly qualified packets on a predeclared, complete origin cohort."""

import argparse
from datetime import datetime
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from research.tools.full_forecast_packet import verify
from research.tools.joint_score_distribution import read_checked
from research.tools.packet_preflight import qualify
from research.tools.settle_full_forecast import score

METRICS = ("net_points", "gross_points", "hit_points", "xi_points", "captain_points", "autosub_points")


def bound(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Digest mismatch for {path.name}")
    return raw


def consolidate(reports, baseline, arms):
    """Score the complete fixed cohort, retaining any missing observations."""
    pairs = {}
    for arm in arms:
        blocked, deltas, totals = [], [], {method: dict.fromkeys(METRICS, 0) for method in (baseline, arm)}
        for report in reports:
            rows = report["decisions"]
            if any(rows.get(m, {}).get("status") != "scored" for m in (baseline, arm)):
                blocked.append(report["week"])
                continue
            for method in totals:
                for field in METRICS:
                    totals[method][field] += rows[method][field]
            deltas.append({"week": report["week"],
                           "delta": rows[arm]["net_points"] - rows[baseline]["net_points"]})
        complete = not blocked
        pairs[arm] = {"matched_rounds": len(deltas), "blocked_rounds": blocked,
                      "round_deltas": deltas, "complete": complete,
                      "complete_cohort_totals": totals if complete else None,
                      "complete_cohort_net_delta": sum(row["delta"] for row in deltas) if complete else None}
    return pairs


def verify_plan(config, root, first_deadline):
    """Check retained provider evidence for the predeadline evaluation plan."""
    plan = config["registration"]
    delivery = bound(root / plan["delivery"], plan["delivery_sha256"])
    response = bound(root / plan["provider_response"], plan["provider_sha256"])
    head, payload = response.replace(b"\r\n", b"\n").split(b"\n\n", 1)
    status, *headers = head.splitlines()
    dates = [line.split(b":", 1)[1].decode("ascii").strip()
             for line in headers if line.lower().startswith(b"date:")]
    if status.split()[1:2] != [b"200"] or len(dates) != 1:
        raise ValueError("Registration requires successful timestamped provider metadata")
    observed = parsedate_to_datetime(dates[0])
    metadata = json.loads(payload)
    created = datetime.fromisoformat(metadata["created_at"])
    identity = plan["identity"]
    workflow = metadata["workflow_run"]
    if (observed.utcoffset() is None or created.utcoffset() is None
            or not created <= observed < first_deadline
            or metadata["digest"] != f"sha256:{plan['delivery_sha256']}"
            or metadata["name"] != identity["artifact_name"]
            or str(workflow["repository_id"]) != str(identity["repository"])
            or str(workflow["id"]) != str(identity["run"])):
        raise ValueError("Registration identity or predeadline publication differs")
    fields = ("season", "revision", "expected_weeks", "baseline_decision", "challenger_decisions")
    with ZipFile(BytesIO(delivery)) as archive:
        if archive.namelist() != ["plan.json"] or json.loads(archive.read("plan.json")) != {
            field: config[field] for field in fields
        }:
            raise ValueError("Published registration does not bind the fixed cohort")
    return {"artifact_sha256": plan["delivery_sha256"], "observed_at": observed.isoformat()}


def batch(config, root, *, rehearsal=False):
    baseline, arms = config["baseline_decision"], config["challenger_decisions"]
    if not arms or baseline in arms or len(set(arms)) != len(arms):
        raise ValueError("Predeclare distinct challenger decisions")
    entries = config["origins"]
    expected = config["expected_weeks"]
    if (not expected or expected != sorted(set(expected))
            or [row["week"] for row in entries] != expected):
        raise ValueError("Supply all predeclared origins once in chronological order")
    reports, prior_deadline, packet_digests = [], None, set()
    registration = None
    for entry in entries:
        packet = bound(root / entry["packet"], entry["packet_sha256"])
        manifest = verify(packet)
        deadline = datetime.fromisoformat(manifest["deadline"])
        if (manifest["schema"] != 2 or manifest["week"] != entry["week"]
                or manifest["season"] != config["season"] or manifest["revision"] != config["revision"]
                or deadline.utcoffset() is None or (prior_deadline is not None and deadline <= prior_deadline)
                or entry["packet_sha256"] in packet_digests):
            raise ValueError("Packet season, revision or chronology differs from predeclared cohort")
        if prior_deadline is None and not rehearsal:
            registration = verify_plan(config, root, deadline)
        prior_deadline = deadline
        packet_digests.add(entry["packet_sha256"])
        if rehearsal:
            if manifest["authorization"] != "rehearsal_only":
                raise ValueError("Rehearsal mode accepts rehearsal packets only")
            report = qualify(packet)
            with ZipFile(BytesIO(packet)) as archive:
                options = json.loads(archive.read("forecasts.json"))["decisions"]["1"]
        else:
            checked = bound(root / entry["checked"], entry["checked_sha256"])
            report = score(packet, bound(root / entry["delivery"], entry["delivery_sha256"]),
                           bound(root / entry["provider_response"], entry["provider_sha256"]),
                           read_checked(BytesIO(checked)), **entry["identity"])
            options = report["decisions"]
        if not ({baseline, *arms} <= options.keys()):
            raise ValueError("A packet lacks a predeclared decision arm")
        reports.append({"week": manifest["week"], "packet_sha256": entry["packet_sha256"], **report})
    return {"classification": ("Offline structural rehearsal; no outcome scoring or authorization" if rehearsal
                               else "Matched sealed-decision audit; provider receipt authenticity required"),
            "registration": registration, "season": config["season"], "baseline": baseline, "expected_weeks": expected, "origins": reports,
            "paired_decisions": None if rehearsal else consolidate(reports, baseline, arms)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("sha256", help="trusted predeclared manifest digest")
    parser.add_argument("--rehearsal", action="store_true")
    opts = parser.parse_args()
    config = json.loads(bound(opts.manifest, opts.sha256))
    print(json.dumps(batch(config, opts.manifest.parent, rehearsal=opts.rehearsal), sort_keys=True, indent=2))
