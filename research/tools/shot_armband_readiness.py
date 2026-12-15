"""Audit historical deadline support for two unregistered research candidates."""

from collections import Counter, defaultdict
import json

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.commentary_exposure import load_exposure


def shot_support(snapshot, exposures):
    """Index exact season fixtures before the target and usable receipt cutoff."""
    calendar = {f.fixture_id: f for f in snapshot.fixtures}
    players = {p.player_id: p for p in snapshot.players if p.buyable}
    checked = defaultdict(set)
    for exposure in exposures:
        if not before_deadline(exposure["available_at"], snapshot.deadline):
            continue
        fixture = calendar.get(exposure["fixture"])
        pid = exposure["player"]
        if (fixture is None or fixture.week != exposure["week"] or fixture.week >= snapshot.week
                or fixture.kickoff_at != exposure["kickoff"] or fixture.finished is not True
                or exposure["club"] not in (fixture.home, fixture.away)
                or not before_deadline(fixture.kickoff_at, exposure["available_at"])):
            raise ValueError("Shot exposure does not bind a prior checked market fixture")
        if pid in players and players[pid].club == exposure["club"]:
            checked[pid].add(fixture.fixture_id)
    return checked



def single_future_clubs(snapshot):
    if snapshot.week not in snapshot.covered_weeks:
        return set()
    scheduled = defaultdict(list)
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            for club in (fixture.home, fixture.away):
                scheduled[club].append(fixture)
    return {club for club, matches in scheduled.items() if len(matches) == 1
            and matches[0].kickoff_at is not None
            and matches[0].finished is not True
            and before_deadline(snapshot.deadline, matches[0].kickoff_at)}


def origin_coverage(snapshot, captures, exposures):
    shots = shot_support(snapshot, exposures)
    usage = defaultdict(set)
    for row in usage_labels(snapshot, captures):
        if row.week >= snapshot.week or not before_deadline(row.available_at, snapshot.deadline):
            raise ValueError("Usage is not earlier than the forecast")
        usage[row.player_id].add(row.week)
    single_fixture = single_future_clubs(snapshot)
    scopes = defaultdict(Counter)
    for p in snapshot.players:
        if not p.buyable:
            continue
        for scope in ("all", p.position):
            counts = scopes[scope]
            counts["buyable"] += 1
            counts["single_future_fixture"] += p.club in single_fixture
            counts["at_least_one_usage_round"] += bool(usage[p.player_id])
            counts["older_own_at_least_six_rounds"] += len(usage[p.player_id]) >= 6
            counts["two_shot_fixtures_plus_usage"] += (len(shots[p.player_id]) >= 2
                                                       and bool(usage[p.player_id])
                                                       and p.club in single_fixture)
    return {role: dict(counts) for role, counts in sorted(scopes.items())}


def run():
    exposures, _, _, evidence = load_exposure(range(3, 15))
    origins = {}
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        origins[snapshot.week] = {"input_sha256": digest, "deadline": snapshot.deadline.isoformat(),
                                  "coverage": origin_coverage(snapshot, captures, exposures)}
    return {"classification": "Historical source readiness only; no forecast or trial",
            "shot_source_evidence": evidence, "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
