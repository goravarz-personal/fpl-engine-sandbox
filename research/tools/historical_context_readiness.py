"""Verify context availability at the upcoming deadline using retained public receipts.

This checks sources only. It does not run, register or publish a forecast.
"""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from fpl_engine.forecast import Fixture, before_deadline
from research.tools.official_team_shots import ARCHIVES, BATCHES, run as shot_receipts
from research.tools.opponent_components import context_coverage
from research.tools.venue_shot_features import FIELDS, feature_windows

ROOT = Path("experiments/context")
INDEX = ROOT / "gw3-gw7-received-2026-12-08/official-inputs.zip"
INDEX_SHA = "6626f430fe081d7ad1903bb88a732dbdac12657d6f2baaa96cecc4b834d4aec8"


def load_index():
    if sha256(INDEX.read_bytes()).hexdigest() != INDEX_SHA:
        raise ValueError("Historical context index digest changed")
    with ZipFile(INDEX) as archive:
        bootstrap = json.loads(archive.read("bootstrap.json"))
        raw = json.loads(archive.read("fixtures.json"))
        receipts = json.loads(archive.read("receipts.json"))
        for name in ("bootstrap", "fixtures"):
            if sha256(archive.read(f"{name}.json")).hexdigest() != receipts[name]["digest"]:
                raise ValueError("Historical context index member changed")
    next_round, = [x for x in bootstrap["events"] if x["is_next"]]
    deadline = datetime.fromisoformat(next_round["deadline_time"])
    if not all(before_deadline(datetime.fromisoformat(receipts[name]["available_at"]), deadline)
               for name in ("bootstrap", "fixtures")):
        raise ValueError("Historical context index did not predate the deadline")
    year = datetime.fromisoformat(bootstrap["events"][0]["deadline_time"]).year
    fixtures = tuple(Fixture(f["id"], f["event"], f["team_h"], f["team_a"],
                             datetime.fromisoformat(f["kickoff_time"]) if f["kickoff_time"] else None,
                             f["finished"]) for f in raw if f["event"] is not None)
    snapshot = SimpleNamespace(season=f"{year}-{(year + 1) % 100:02d}", week=next_round["id"],
                               deadline=deadline, fixtures=fixtures)
    return snapshot, bootstrap


def run():
    snapshot, bootstrap = load_index()
    deadline = snapshot.deadline
    extra = [(name, ROOT / name / "captures.zip", digest)
             for name, digest in ARCHIVES.items() if "received" in name]
    sheets, reports = {}, []
    context = context_coverage(snapshot, bootstrap, additional_archives=extra,
                               team_reports=reports, match_squads=sheets)
    shots, failures = {}, {}
    for batch in BATCHES:
        batch_result = shot_receipts(batch=batch, deadline=deadline)
        if shots.keys() & batch_result["fixtures"].keys():
            raise ValueError("Duplicate shot fixtures across historical batches")
        shots.update(batch_result["fixtures"])
        failures.update(batch_result["rejected"])
    windows = feature_windows(snapshot, bootstrap, shots)
    lookup = {f.fixture_id: f for f in snapshot.fixtures}
    next_matches = [f for f in snapshot.fixtures if f.week == snapshot.week]
    matchup_counts = Counter()
    for f in next_matches:
        for metric in FIELDS:
            home = windows.get((f.home, "home"), {})
            away = windows.get((f.away, "away"), {})
            if all(f"{side}_{metric}" in rates for side in ("for", "against") for rates in (home, away)):
                matchup_counts[metric] += 1
    return {"classification": "Source-only readiness at last known official deadline; no forecast",
            "official_index_sha256": INDEX_SHA, "deadline": deadline.isoformat(), "week": snapshot.week,
            "context_sha256": context["archive_sha256"],
            "match_sheets_by_week": dict(Counter(lookup[fid].week for fid in sheets)),
            "shot_receipts_by_week": dict(Counter(lookup[int(fid)].week for fid in shots)),
            "shot_rejections": failures, "venue_profiles": len(windows), "n_upcoming_fixtures": len(next_matches),
            "supported_matching_venue_metrics": dict(matchup_counts)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
