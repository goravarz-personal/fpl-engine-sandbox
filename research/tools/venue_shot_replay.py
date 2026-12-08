"""Fixed exploratory team-venue comparison using completed-match event order."""

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import exp
from statistics import mean
from zipfile import ZipFile

from fpl_engine.forecast import Fixture
from research.tools.historical_context_readiness import INDEX, INDEX_SHA
from research.tools.official_team_shots import BATCHES, run as shot_receipts
from research.tools.venue_shot_features import FIELDS, accumulate, matchup_rate, shrink


def training_rows(fixtures, reports, week, cutoff):
    for fid, row in sorted(reports.items()):
        fixture = fixtures[int(fid)]
        kickoff = datetime.fromisoformat(row["kickoff"])
        if (fixture["event"] is not None and fixture["event"] < week and kickoff < cutoff
                and fixture["finished"] is True and fixture["kickoff_time"]
                and kickoff == datetime.fromisoformat(fixture["kickoff_time"])):
            yield fixture, row["teams"]


def run():
    if sha256(INDEX.read_bytes()).hexdigest() != INDEX_SHA:
        raise ValueError("Historical context index digest changed")
    with ZipFile(INDEX) as bundle:
        fixtures = {row["id"]: row for row in json.loads(bundle.read("fixtures.json"))}
    reports = {}
    for batch in BATCHES:
        items = shot_receipts(batch=batch)["fixtures"]
        if reports.keys() & items.keys():
            raise ValueError("Duplicate fixture across shot batches")
        reports.update(items)
    result = {}
    for week in (13, 14):
        targets = [f for f in fixtures.values() if f["event"] == week]
        cutoff = min(datetime.fromisoformat(f["kickoff_time"]) for f in targets) - timedelta(days=1)
        groups, league = defaultdict(list), defaultdict(list)
        for fixture, teams in training_rows(fixtures, reports, week, cutoff):
            accumulate(groups, league, fixture["team_h"], fixture["team_a"], teams)
        windows = shrink(groups, league)
        deltas, covered = defaultdict(list), defaultdict(int)
        for target in targets:
            if target["finished"] is not True:
                continue
            teams = reports[str(target["id"])]["teams"]
            fixture = Fixture(target["id"], week, target["team_h"], target["team_a"])
            for club, side, goals in ((fixture.home, "home", target["team_h_score"]),
                                      (fixture.away, "away", target["team_a_score"])):
                for metric in FIELDS:
                    if metric not in teams[side] or not league[side, f"for_{metric}"]:
                        continue
                    prior = mean(league[side, f"for_{metric}"])
                    adjusted = matchup_rate(windows, fixture, club, metric)
                    covered[metric] += adjusted is not None
                    fit = adjusted if adjusted is not None else prior
                    observed = teams[side][metric]
                    deltas[metric].append((abs(prior-observed), abs(fit-observed)))
                    if metric == "xg":
                        deltas["realized_goals"].append((abs(prior-goals), abs(fit-goals)))
                        deltas["opposing_clean_sheet_brier"].append(((exp(-prior)-(goals == 0))**2,
                                                                    (exp(-fit)-(goals == 0))**2))
        result[week] = {"training_cutoff_proxy": cutoff.isoformat(), "supported": dict(covered),
                        "metrics": {key: {"n": len(values), "league_error": mean(a for a, _ in values),
                                          "venue_error": mean(b for _, b in values)}
                                    for key, values in sorted(deltas.items())}}
    return {"classification": "Exploratory completed-match replay; source receipts postdate target deadlines",
            "official_index_sha256": INDEX_SHA, "origins": result}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
