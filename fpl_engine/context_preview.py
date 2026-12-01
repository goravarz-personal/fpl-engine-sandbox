"""Export observed club context for a future gameweek without changing predictions."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.context_inputs import load_context
from fpl_engine.football import build_features
from fpl_engine.forecast import before_deadline
from fpl_engine.settlement import archived_snapshot
from fpl_engine.snapshots import CaptureEvidence


def read_reports(context_directory: Path, season: str, as_of: datetime):
    archive = context_directory / "captures.zip"
    evidence = json.loads((context_directory / "evidence.json").read_bytes())
    if sha256(archive.read_bytes()).hexdigest() != evidence["sha256"]:
        raise ValueError("Context archive digest mismatch")
    reports = []
    with ZipFile(archive) as package:
        manifest = json.loads(package.read("batch.json"))
        for match in manifest["success"]:
            body = package.read(f"{match['fixture']}/context.json")
            record = json.loads(package.read(f"{match['fixture']}/evidence.json"))
            if match["sha256"] != record["context_sha256"] or match["available_at"] != record["available_at"]:
                raise ValueError("Context receipt does not match batch entry")
            for key, receipt in record["receipts"].items():
                raw = package.read(f"{match['fixture']}/{key}.json")
                if sha256(raw).hexdigest() != receipt["sha256"]:
                    raise ValueError("Source receipt digest mismatch")
            captured = datetime.fromisoformat(match["available_at"])
            if not before_deadline(captured, as_of):
                continue
            context = load_context(body, CaptureEvidence(
                "Official Premier League match data", str(match["fixture"]), match["sha256"],
                captured, captured, "Retained public HTTPS receipt",
            ), season=season, deadline=as_of)
            reports.extend(context.reports)
    return tuple(reports), evidence["sha256"]


def preview(artifact: Path, context_directory: Path, as_of: datetime) -> dict:
    _, digest, snapshot = archived_snapshot(artifact)
    if not before_deadline(as_of, snapshot.deadline):
        raise ValueError("Context cutoff must precede the target deadline")
    if any(before_deadline(as_of, captured) for captured in
           (snapshot.players_captured_at, snapshot.fixtures_captured_at)):
        raise ValueError("Forecast captures were not available at the context cutoff")
    reports, source = read_reports(context_directory, snapshot.season, as_of)
    results = []
    for fixture in snapshot.fixtures:
        if fixture.week != snapshot.week or fixture.kickoff_at is None:
            continue
        for club, opponent in ((fixture.home, fixture.away), (fixture.away, fixture.home)):
            features = build_features(
                deadline=as_of, kickoff=fixture.kickoff_at, club=club, opponent=opponent,
                player=-1, fixture_id=fixture.fixture_id, opposing_player=None,
                appointments=(), reports=tuple(reports), weather=(),
            )
            results.append({
                "fixture": fixture.fixture_id, "club": club, "opponent": opponent,
                "last_observed_manager": features.manager, "last_observed_formation": features.formation,
                "observed_match_count": features.manager_matches,
                "observed_h2h_matches": features.manager_head_to_head,
            })
    return {"classification": "prospective context diagnostic; not fitted or used in frozen predictions",
            "recommendation_sha256": digest, "context_archive_sha256": source,
            "week": snapshot.week, "as_of": as_of.isoformat(),
            "confirmed_prior_team_reports": len(reports), "fixtures": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("context", type=Path)
    parser.add_argument("--as-of", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    print(json.dumps(preview(args.artifact, args.context, args.as_of), indent=2))


if __name__ == "__main__":
    main()
