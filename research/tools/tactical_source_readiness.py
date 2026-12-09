"""Measure retained possession source eligibility without generating predictions."""

import json
from collections import Counter
from datetime import datetime
from hashlib import sha256
from zipfile import ZipFile

from fpl_engine.snapshots import CaptureEvidence
from research.tools.historical_context_readiness import load_index
from research.tools.official_team_shots import BATCHES, SOURCES, run as verified_shots
from research.tools.tactical_channel_inputs import admit_rows
from research.tools.team_style_evidence import proxy_values


def possession_receipts(snapshot, bootstrap):
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    clubs = {t["id"]: str(t["code"]) for t in bootstrap["teams"]}
    normalized, rejected = [], Counter()
    for batch, (manifest, filename) in BATCHES.items():
        report = verified_shots(deadline=snapshot.deadline, batch=batch, include_identity_receipt=True)
        rejected.update(report["rejected"].values())
        with ZipFile(SOURCES / "official" / filename) as package:
            for fid, row in report["fixtures"].items():
                fixture = fixtures.get(int(fid))
                if (fixture is None or fixture.finished is not True or fixture.week >= snapshot.week
                        or fixture.kickoff_at != datetime.fromisoformat(row["kickoff"])):
                    rejected["unreconciled_or_nonprior_fpl_fixture"] += 1
                    continue
                fields = {"fixture_id": fixture.fixture_id, "kickoff_at": row["kickoff"],
                          "home": fixture.home, "away": fixture.away, "checked": True}
                for entry in json.loads(package.read(f"{fid}.json")):
                    venue = entry["side"].lower()
                    if str(entry["teamId"]) != clubs[fields[venue]]:
                        raise ValueError("Possession provider ID does not reconcile to the FPL club")
                    fields[f"{venue}_possession"] = proxy_values(entry["stats"]).get("possession_percent")
                body = json.dumps({"season": snapshot.season, "possession": [fields]},
                                  sort_keys=True).encode()
                captured = datetime.fromisoformat(row["available_at"])
                available = max(captured, datetime.fromisoformat(row["identity_available_at"]))
                normalized.append((body, CaptureEvidence(
                    str(SOURCES / manifest), "normalized-official-v1", sha256(body).hexdigest(),
                    captured, available, f"Verified retained match and stats receipts for {fid}")))
    return normalized, rejected


def run():
    snapshot, bootstrap = load_index()
    receipts, rejected = possession_receipts(snapshot, bootstrap)
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    rows = admit_rows(snapshot, fixtures, receipts, "possession")
    deadlines = {event["id"]: datetime.fromisoformat(event["deadline_time"])
                 for event in bootstrap["events"]}
    # Compare to actual receipt times rather than historical publication assumptions.
    coverage = {}
    for week in (13, 14, snapshot.week):
        prior = [row for fixture, available, row in rows
                 if fixture.week < week and available < deadlines[week]]
        coverage[week] = {"received_prior_fixtures": len(prior),
                          "paired_possession": sum(row["home_possession"] is not None
                                                  and row["away_possession"] is not None for row in prior)}
    return {"classification": "Source readiness only", "by_origin": coverage, "rejected": dict(rejected)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
