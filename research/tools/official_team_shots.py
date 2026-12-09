"""Verify Premier League match statistics against retained full-time identities."""
import argparse
from contextlib import ExitStack
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from fpl_engine.forecast import before_deadline
from research.tools.shot_source_expansion import evidence_for

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "research/sources"
BATCHES = {
    "gw3-7": ("official-team-shot-gw3-7-receipts.json", "team-shot-gw3-7-receipts-2026-12-08.zip"),
    "gw9-12": ("official-team-shot-receipts.json", "team-shot-receipts-2026-12-08.zip"),
    "gw8": ("official-team-shot-gw8-receipts.json", "team-shot-gw8-receipts-2026-12-08.zip"),
    "gw13-14": ("official-team-shot-gw13-14-receipts.json", "team-shot-gw13-14-receipts-2026-12-08.zip"),
}
API = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
ARCHIVES = {
    "gw3-gw7-received-2026-12-08": "c4a6c018389fa47bb18c7a7be47083cad9bc5dbfc4ad3e0ec843c305965f6c4f",
    "gw13-received-2026-12-08": "c8485fd921141c28586a5363ae6987cb222b491229ed6aee29259f96c5e9f447",
    "gw14-received-2026-12-08": "bd3d5e847cd0aa6ca2f9c24dad2b9e2526e33b23d47d59b746a95fe85532ceee",
    "gw8-received-2026-12-08": "9eeb25dd2e4b9a5192e54487cd5eedb24bf6309c57eaf10a2f080a9b98c12bcd",
    "gw9-gw11": "d25976a2ae341eb20b03d689e9f00a6fba4674ee6e6952b098090d912aea0c5e",
    "gw12-batch": "1dd2edddb9704a72c2a545f3192ef2ec4afe03b6b9cd1032b50b730edf37c564",
}
COUNTS = {
    "shots": "totalScoringAtt",
    "shots_on_target": "ontargetScoringAtt",
    "team_saves": "saves",
    "set_play_attempts": "attSetpiece",
    "corner_attempts": "attCorner",
    "free_kick_attempts": "attFreekickTotal",
}
RATES = {
    "xg": "expectedGoals",
    "xg_on_target": "expectedGoalsOnTarget",
    "xg_on_target_conceded": "expectedGoalsOnTargetConceded",
}


def metrics(data, match):
    by_side = {record["side"]: record for record in data}
    if len(data) != 2 or by_side.keys() != {"Home", "Away"}:
        raise ValueError("Shot statistics require distinct home and away rows")
    normalized = {}
    for side, row in by_side.items():
        expected = match[f"{side.lower()}Team"]
        if str(row["teamId"]) != str(expected["id"]):
            raise ValueError("Shot statistics team identity differs from match")
        values = row["stats"]
        if values.get("goals") != expected["score"]:
            raise ValueError("Shot statistics score differs from match")
        fields = {"provider_team_id": str(expected["id"])}
        for field, key in (COUNTS | RATES).items():
            value = values.get(key)
            if value is None:
                continue
            if type(value) not in (int, float) or not isfinite(value) or value < 0:
                raise ValueError(f"Invalid team shot statistic {key}")
            if field in COUNTS:
                if value != int(value):
                    raise ValueError(f"Invalid team event count {key}")
                value = int(value)
            fields[field] = value
        if {"shots", "shots_on_target"} <= fields.keys() and fields["shots_on_target"] > fields["shots"]:
            raise ValueError("Team shots on target exceed total shots")
        normalized[side.lower()] = fields
    return normalized


def admit(payload, receipt, match, *, deadline=None):
    evidence = evidence_for(receipt, payload)
    code = receipt["provider_match_code"]
    if evidence.source != f"{API}/v3/matches/{code}/stats" or int(match["matchId"]) != code:
        raise ValueError("Shot statistics do not match the archived provider fixture")
    kickoff = datetime.fromisoformat(match["kickoff"]).replace(tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
    if match["period"] != "FullTime" or not before_deadline(kickoff, evidence.available_at):
        raise ValueError("Shot statistics require a completed prior fixture")
    if deadline is not None and not before_deadline(evidence.available_at, deadline):
        raise ValueError("Shot statistics receipt does not predate deadline")
    return {"available_at": evidence.available_at.isoformat(), "kickoff": kickoff.isoformat(),
            "provider_match_code": code, "teams": metrics(json.loads(payload), match)}


def run(raw=None, *, download=False, deadline=None, batch="gw9-12", include_identity_receipt=False):
    receipt_file, zip_file = BATCHES[batch]
    manifest_path = SOURCES / receipt_file
    manifest = json.loads(manifest_path.read_bytes())
    result, rejected = {}, {}
    with ExitStack() as stack:
        retained = (stack.enter_context(ZipFile(SOURCES / "official" / zip_file))
                    if raw is None else None)
        archives = {}
        groups = {receipt["context_archive"] for receipt in manifest.values()}
        for group in sorted(groups):
            digest = ARCHIVES[group]
            path = ROOT / "experiments/context" / group / "captures.zip"
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("Archived match identity source digest changed")
            archives[group] = stack.enter_context(ZipFile(path))
        for fixture, receipt in manifest.items():
            if "sha256" not in receipt:
                rejected[fixture] = receipt["error"]
                continue
            filename = f"{fixture}.json"
            path = raw / filename if raw is not None else None
            if download and path is not None and not path.exists():
                with urlopen(receipt["url"], timeout=30) as response:
                    body = response.read(receipt["bytes"] + 1)
                evidence_for(receipt, body)
                raw.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as output:
                    output.write(body)
            archive = archives[receipt["context_archive"]]
            member = receipt["context_member"]
            mapping = json.loads(archive.read(member))
            if (mapping["mapping"]["fixture_id"], mapping["mapping"]["provider_match_code"]) != (
                int(fixture), receipt["provider_match_code"]
            ):
                raise ValueError("Shot statistics fixture mapping changed")
            if mapping["receipts"]["match"]["source"] != f"{API}/v2/matches/{receipt['provider_match_code']}":
                raise ValueError("Archived match identity endpoint changed")
            summary = archive.read(member.removesuffix("evidence.json") + "match.json")
            if sha256(summary).hexdigest() != mapping["receipts"]["match"]["sha256"]:
                raise ValueError("Archived match identity receipt changed")
            try:
                if deadline is not None and not before_deadline(datetime.fromisoformat(mapping["available_at"]), deadline):
                    raise ValueError("Match identity receipt does not predate deadline")
                payload = retained.read(filename) if retained is not None else path.read_bytes()
                result[fixture] = admit(payload, receipt, json.loads(summary), deadline=deadline)
                if include_identity_receipt:
                    result[fixture]["identity_available_at"] = mapping["available_at"]
            except ValueError as exc:
                rejected[fixture] = str(exc)
    return {"classification": "Completed-match PL team aggregates; player shot links and first publication unverified",
            "deadline": deadline.isoformat() if deadline is not None else None, "fixtures": result,
            "rejected": rejected, "source_receipts": str(manifest_path.relative_to(ROOT))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, nargs="?")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--deadline", type=datetime.fromisoformat)
    parser.add_argument("--batch", choices=BATCHES, default="gw9-12")
    args = parser.parse_args()
    print(json.dumps(run(args.raw, download=args.download, deadline=args.deadline, batch=args.batch),
                     indent=2, sort_keys=True))
