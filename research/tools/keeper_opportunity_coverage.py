"""Join verified full-match keepers to team-level shots faced for future research."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from zipfile import ZipFile

from fpl_engine.event_training import fixture_event_values
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, ROOT as OFFICIAL, SHA13
from research.tools.historical_context_readiness import INDEX, ROOT, load_index
from research.tools.joint_score_distribution import read_checked
from research.tools.official_team_shots import ARCHIVES, BATCHES, run as shot_receipts
from research.tools.opponent_components import context_coverage


def keeper_observations(snapshot, bootstrap, squads, shots, rows, *, membership_times=None):
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    keepers = {p["id"] for p in bootstrap["elements"] if p["element_type"] == 1}
    clubs_by_week = Counter((club, fixture.week) for fixture in fixtures.values()
                            for club in (fixture.home, fixture.away))
    team_codes = {p["id"]: str(p["code"]) for p in bootstrap["teams"]}
    for event, (payload, available) in sorted(rows.items()):
        if event >= snapshot.week or not before_deadline(available, snapshot.deadline):
            continue
        for keeper in json.loads(payload)["elements"]:
            if keeper["id"] not in keepers or len(keeper["explain"]) != 1:
                continue
            explanation, = keeper["explain"]
            fid, pid = explanation["fixture"], keeper["id"]
            fixture, team_shots = fixtures.get(fid), shots.get(str(fid))
            if (fixture is None or fixture.week != event or fixture.finished is not True or team_shots is None
                    or fixture.kickoff_at is None or not before_deadline(fixture.kickoff_at, available)
                    or datetime.fromisoformat(team_shots["kickoff"]) != fixture.kickoff_at
                    or not before_deadline(datetime.fromisoformat(team_shots["available_at"]), snapshot.deadline)):
                continue
            clubs = squads.get(fid, {}).get(pid, set())
            if len(clubs) != 1:
                continue
            club, = clubs
            if club not in (fixture.home, fixture.away):
                continue
            if clubs_by_week[club, event] != 1:
                continue
            if (team_shots["teams"]["home"]["provider_team_id"] != team_codes[fixture.home]
                    or team_shots["teams"]["away"]["provider_team_id"] != team_codes[fixture.away]):
                raise ValueError("Goalkeeper shot fixture team identity differs")
            value = fixture_event_values(keeper, explanation, single_club_fixture=True)
            if (value.get("starts"), value.get("minutes")) != (1, 90):
                continue
            opponent = "away" if club == fixture.home else "home"
            on_target = team_shots["teams"][opponent].get("shots_on_target")
            saves = value.get("saves")
            if type(saves) is not int or on_target is None or not 0 <= saves <= on_target:
                continue
            record = {"week": event, "fixture": fid, "keeper": pid, "club": club, "saves": saves,
                      "opposing_team_shots_on_target": on_target}
            if membership_times is not None:
                membership = membership_times.get((fid, club))
                if membership is None or not before_deadline(membership, snapshot.deadline):
                    continue
                record["available_at"] = max(available, membership,
                                             datetime.fromisoformat(team_shots["available_at"])).isoformat()
            yield record


def run(*, with_timestamps=False):
    snapshot, bootstrap = load_index()
    sheets, reports = {}, []
    context = context_coverage(snapshot, bootstrap, match_squads=sheets, team_reports=reports, additional_archives=[
        (name, ROOT / name / "captures.zip", digest) for name, digest in ARCHIVES.items() if "received" in name
    ])
    with ZipFile(INDEX) as package:
        metadata = json.loads(package.read("receipts.json"))
        rows = {}
        for week in range(3, 8):
            name = f"event_{week}"
            raw = package.read(f"{name}.json")
            if sha256(raw).hexdigest() != metadata[name]["digest"]:
                raise ValueError("Historical checked event digest changed")
            rows[week] = raw, datetime.fromisoformat(metadata[name]["available_at"])
    _, captures = read_input_archive(GW13, SHA13)
    rows.update({week: (raw, receipt.available_at)
                 for week in range(8, 13) for raw, receipt in (captures[f"raw_event_{week}"],)})
    for week in (13, 14):
        raw, receipt = read_checked(OFFICIAL / f"gw{week}-checked-receipts.zip")["event"]
        rows[week] = raw, receipt.available_at
    shots = {}
    for batch in BATCHES:
        batch_shots = shot_receipts(batch=batch, deadline=snapshot.deadline)["fixtures"]
        if shots.keys() & batch_shots.keys():
            raise ValueError("Duplicate shot fixture across batches")
        shots.update(batch_shots)
    times = {(r.fixture_id, r.club): r.published_at for r in reports} if with_timestamps else None
    observations = list(keeper_observations(snapshot, bootstrap, sheets, shots, rows, membership_times=times))
    return {"classification": "Verified full-match keeper to opposing team shot proxy, no direct shot links",
            "context_sha256": context["archive_sha256"], "fixture_keepers": len(observations),
            "by_week": dict(Counter(row["week"] for row in observations)),
            "keepers": len({row["keeper"] for row in observations}), "observations": observations}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
