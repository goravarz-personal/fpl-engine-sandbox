"""Audit team tactical proxy coverage in the retained official match-stat receipts."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from math import isfinite
from statistics import mean
from zipfile import ZipFile

from research.tools.historical_context_readiness import load_index
from research.tools.official_team_shots import BATCHES, SOURCES, run as verified_shots

FIELDS = {
    "possession_percent": "possessionPercentage",
    "final_third_entries": "finalThirdEntries",
    "opponent_box_touches": "touchesInOppBox",
    "big_chances_created": "bigChanceCreated",
    "fast_break_shots": "attFastbreak",
    "attacking_third_recoveries": "possWonAtt3rd",
    "set_play_attempts": "attSetpiece",
    "penalties_faced": "penaltyFaced",
}


def proxy_values(stats):
    values = {}
    for name, field in FIELDS.items():
        v = stats.get(field)
        if v is None:
            continue
        if (type(v) not in (int, float) or not isfinite(v) or v < 0
                or (name == "possession_percent" and v > 100)
                or (name != "possession_percent" and int(v) != v)):
            raise ValueError(f"Invalid provider team statistic {field}")
        values[name] = v
    return values


def chronological_stability(observations, fit_through_week=6):
    """Compare past club/venue rates with past league/venue rates."""
    league, clubs = defaultdict(list), defaultdict(list)
    for week, club, side, name, value in observations:
        if week <= fit_through_week:
            league[side, name].append(value)
            clubs[club, side, name].append(value)
    errors = defaultdict(list)
    for week, club, side, name, value in observations:
        history = clubs[club, side, name]
        if week <= fit_through_week or len(history) < 2:
            continue
        baseline = mean(league[side, name])
        predicted = (sum(history) + 4 * baseline) / (len(history) + 4)
        errors[name].append((abs(baseline - value), abs(predicted - value)))
    return {
        "fit_through_week": fit_through_week,
        "league_prior_matches": 4,
        "minimum_club_venue_matches": 2,
        "metrics": {
            name: {"n": len(rows), "league_venue_mae": mean(row[0] for row in rows),
                   "club_venue_mae": mean(row[1] for row in rows)}
            for name, rows in sorted(errors.items())
        },
    }


def run():
    snapshot, bootstrap = load_index()
    fixtures = {r.fixture_id: r for r in snapshot.fixtures}
    teams = {club["id"]: str(club["code"]) for club in bootstrap["teams"]}
    coverage, grouped, unsupported = Counter(), defaultdict(list), Counter()
    checked = 0
    observations = []
    for batch, (_, filename) in BATCHES.items():
        verified = verified_shots(deadline=snapshot.deadline, batch=batch)["fixtures"]
        with ZipFile(SOURCES / "official" / filename) as archive:
            for fid, evidence in verified.items():
                fixture = fixtures.get(int(fid))
                if (fixture is None or fixture.week >= snapshot.week or fixture.finished is not True
                        or fixture.kickoff_at != datetime.fromisoformat(evidence["kickoff"])):
                    continue
                checked += 1
                raw = json.loads(archive.read(f"{fid}.json"))
                for row in raw:
                    side = row["side"].lower()
                    club = fixture.home if side == "home" else fixture.away
                    if teams[club] != str(row["teamId"]):
                        raise ValueError("Team tactical proxy identity mismatch")
                    values = proxy_values(row["stats"])
                    coverage.update(values.keys())
                    unsupported.update(FIELDS.keys() - values.keys())
                    for name, value in values.items():
                        observations.append((fixture.week, club, side, name, value))
                        grouped[club, side, name].append(value)
    rates = [{"club": club, "venue": side, "metric": metric, "n": len(values), "mean": mean(values)}
             for (club, side, metric), values in sorted(grouped.items())]
    return {"classification": "Official team-level descriptive proxies, no player matchup or live forecast",
            "verified_fixtures": checked, "coverage": dict(coverage), "missing": dict(unsupported), "rates": rates,
            "retrospective_stability": chronological_stability(observations)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
