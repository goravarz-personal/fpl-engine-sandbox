"""As-of team attack/defence aggregates for future paired model research."""

from collections import defaultdict
from datetime import datetime
import json
from statistics import mean

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.official_team_shots import BATCHES, run as shot_receipts

FIELDS = ("xg", "shots", "shots_on_target", "set_play_attempts")
MIN_MATCHES = 3
PRIOR_MATCHES = 5


def feature_windows(snapshot, bootstrap, reports):
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    codes = {row["id"]: str(row["code"]) for row in bootstrap["teams"]}
    groups, population = defaultdict(list), defaultdict(list)
    seen = set()
    for key, evidence in reports.items():
        fid = int(key)
        if fid in seen:
            raise ValueError("Duplicate official shot fixture")
        seen.add(fid)
        item = fixtures.get(fid)
        received = datetime.fromisoformat(evidence["available_at"])
        kickoff = datetime.fromisoformat(evidence["kickoff"])
        if (item is None or item.week >= snapshot.week or item.finished is not True
                or item.kickoff_at != kickoff or not before_deadline(kickoff, received)
                or not before_deadline(received, snapshot.deadline)):
            continue
        teams = evidence["teams"]
        if teams["home"]["provider_team_id"] != codes[item.home] or teams["away"]["provider_team_id"] != codes[item.away]:
            raise ValueError("Team-shot club mapping differs from the official fixture")
        accumulate(groups, population, item.home, item.away, teams)
    return shrink(groups, population)


def accumulate(groups, population, home, away, teams):
    for venue, club, other in (("home", home, "away"), ("away", away, "home")):
        for side, prefix in ((venue, "for"), (other, "against")):
            for name in FIELDS:
                if name not in teams[side]:
                    continue
                val = teams[side][name]
                metric = f"{prefix}_{name}"
                groups[club, venue, metric].append(val)
                population[venue, metric].append(val)


def shrink(groups, population):
    result = defaultdict(dict)
    for (club, venue, metric), values in sorted(groups.items()):
        if len(values) >= MIN_MATCHES:
            prior = mean(population[venue, metric])
            result[club, venue][metric] = {"matches": len(values),
                                            "rate": (sum(values) + PRIOR_MATCHES*prior)/(len(values)+PRIOR_MATCHES)}
    return result


def matchup_rate(windows, fixture, club, metric):
    """Average the team's for-rate and the opposing venue's against-rate."""
    if metric not in FIELDS:
        raise ValueError("Unknown venue shot metric")
    if club == fixture.home:
        own, other = (club, "home"), (fixture.away, "away")
    elif club == fixture.away:
        own, other = (club, "away"), (fixture.home, "home")
    else:
        raise ValueError("Club is absent from fixture")
    attack = windows.get(own, {}).get(f"for_{metric}")
    resistance = windows.get(other, {}).get(f"against_{metric}")
    if attack is None or resistance is None:
        return None
    return (attack["rate"] + resistance["rate"]) / 2


def audit(path, digest):
    snapshot, captures = read_input_archive(path, digest)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    reports = {}
    rejected = 0
    for batch in BATCHES:
        data = shot_receipts(deadline=snapshot.deadline, batch=batch)
        if reports.keys() & data["fixtures"].keys():
            raise ValueError("Duplicate official shot fixture across batches")
        reports.update(data["fixtures"])
        rejected += len(data["rejected"])
    bound = feature_windows(snapshot, bootstrap, reports)
    return {"week": snapshot.week, "origin_sha256": digest, "admitted_receipts": len(reports),
            "rejected_receipts": rejected, "venue_profiles": len(bound)}


if __name__ == "__main__":
    print(json.dumps({"classification": "Archived source gate, no fitted or live forecast",
                      "origins": [audit(path, digest) for path, digest in ((GW13, SHA13), (GW14, SHA14))]},
                     sort_keys=True, separators=(",", ":")))
