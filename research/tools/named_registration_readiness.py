"""Count verified usage evidence independently of commentary shot availability."""

from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from fpl_engine.forecast import before_deadline
from research.tools.commentary_exposure import official_events
from research.tools.commentary_point_scores import checked_components, rules
from research.tools.historical_context_readiness import load_index
from research.tools.player_commentary_evidence import ARCHIVES, GROUPS, captures


def classify(lineup, fixture_id, codes, labels):
    counts = Counter()
    bound = set()
    for entry in lineup["players"]:
        player = codes.get(str(entry["id"]))
        truth = labels.get((fixture_id, player))
        if player is None or truth is None:
            counts["unbound_or_missing_outcome"] += 1
            continue
        if player in bound:
            raise ValueError("Lineup has a duplicate bound player")
        bound.add(player)
        if truth["minutes"] > 0:
            counts["explicit_positive_minutes"] += 1
        elif entry["position"] == "Substitute" and truth["starts"] == 0:
            counts["explicit_named_unused"] += 1
        else:
            counts["ambiguous_zero_minutes"] += 1
    return counts


def run():
    index, bootstrap = load_index()
    players = defaultdict(set)
    for player in bootstrap["elements"]:
        players[str(player["code"])].add(player["id"])
    codes = {code: next(iter(values)) for code, values in players.items() if len(values) == 1}
    types = {p["id"]: p["element_type"] for p in bootstrap["elements"]}
    teams = {t["id"]: str(t["code"]) for t in bootstrap["teams"]}
    market = {f.fixture_id: f for f in index.fixtures}
    weights, _ = rules(index.season)
    deadlines = {event["id"]: event["deadline_time"] for event in bootstrap["events"]}
    output, available, evidence = {}, [], {}
    participation = Counter((f.week, club) for f in market.values() for club in (f.home, f.away))
    for week, (payload, checked_at, eligible) in sorted(official_events().items()):
        evidence[week] = {"checked_events_sha256": sha256(payload).hexdigest(),
                          "lineup_archive_sha256": ARCHIVES[GROUPS[week]]}
        labels = checked_components(payload, eligible, types, weights)
        counts = Counter()
        for fid, code, bundle, received in captures(week):
            fixture = market[int(fid)]
            lineup, match = bundle["lineups"], bundle["match"]
            kickoff = datetime.fromisoformat(match["kickoff"]).replace(tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
            if (fixture.week != week or not fixture.finished or fixture.kickoff_at != kickoff
                    or int(match["matchId"]) != code
                    or (str(lineup["home_team"]["teamId"]), str(lineup["away_team"]["teamId"]))
                    != (teams[fixture.home], teams[fixture.away])):
                raise ValueError("Named usage fixture identity did not reconcile")
            estimate = Counter()
            for side, club in (("home_team", fixture.home), ("away_team", fixture.away)):
                if participation[week, club] != 1:
                    estimate["ambiguous_double_sides"] += 1
                    continue
                estimate.update(classify(lineup[side], fixture.fixture_id, codes, labels))
            counts.update(estimate)
            available.append((week, max(checked_at, received), estimate))
        output[week] = dict(counts)
    by_deadline = {}
    for week in (13, 14, index.week):
        deadline = datetime.fromisoformat(deadlines[week])
        by_deadline[week] = dict(sum((counts for prior, received, counts in available
                                      if prior < week and before_deadline(received, deadline)), Counter()))
    return {"classification": "Named historical usage only; omitted players have unknown registration",
            "scope": "GW8–14 checked player outcomes plus provider lineups, independent of commentary",
            "source_evidence": evidence, "by_result_week": output, "strict_prior_usage_by_deadline": by_deadline}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
