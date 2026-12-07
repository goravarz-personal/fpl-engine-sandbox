"""Audit receipt-bound club xG, venue, and upcoming opponent coverage."""

from collections import Counter, defaultdict
import json
from statistics import mean

from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage
from research.tools.xg_deadline_adapter import admitted_rows


def team_fixture_totals(fixtures, observed, admitted, squads):
    totals = {}
    for fid, players in observed.items():
        if fid not in squads or not players or any((pid, fid) not in admitted for pid in players):
            continue
        by_club = defaultdict(list)
        for pid in players:
            clubs = squads[fid].get(pid, set())
            if len(clubs) != 1:
                break
            club, = clubs
            by_club[club].append(float(admitted[pid, fid]["expected_goals"]))
        else:
            fixture = fixtures[fid]
            if set(by_club) == {fixture.home, fixture.away}:
                totals[fid] = {club: sum(xg) for club, xg in by_club.items()}
    return totals


def run_origin(path, digest):
    snapshot, receipts = read_input_archive(path, digest)
    squads, identities = {}, {}
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    context = context_coverage(snapshot, bootstrap, appearances=identities, match_squads=squads)
    admitted = admitted_rows(snapshot, receipts, identities, squads)
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    observed = defaultdict(set)
    for name, (body, _) in receipts.items():
        if not name.startswith("raw_event_"):
            continue
        for row in json.loads(body)["elements"]:
            for explanation in row["explain"]:
                if any(field["identifier"] == "minutes" and field["value"] > 0
                       for field in explanation["stats"]):
                    observed[explanation["fixture"]].add(row["id"])
    totals = team_fixture_totals(fixtures, observed, admitted, squads)
    groups = defaultdict(list)
    for fid, xg in totals.items():
        fixture = fixtures[fid]
        groups[fixture.home, "home"].append((xg[fixture.home], xg[fixture.away]))
        groups[fixture.away, "away"].append((xg[fixture.away], xg[fixture.home]))
    upcoming = Counter()
    for f in snapshot.fixtures:
        if f.week == snapshot.week:
            for club, venue, opponent, other in ((f.home, "home", f.away, "away"),
                                                (f.away, "away", f.home, "home")):
                own, rivals = groups[club, venue], groups[opponent, other]
                upcoming["side_fixtures"] += 1
                upcoming["both_venue_rates"] += bool(own and rivals)
                upcoming["both_at_least_three_matches"] += len(own) >= 3 and len(rivals) >= 3
    rates = [{"club": club, "venue": venue, "matches": len(rows),
              "xg": mean(x for x, _ in rows), "xga": mean(x for _, x in rows)}
             for (club, venue), rows in sorted(groups.items()) if rows]
    return {"week": snapshot.week, "source_sha256": digest,
            "context_sha256": context["archive_sha256"], "match_sheets": len(squads),
            "complete_xg_fixtures": len(totals), "upcoming": upcoming, "venue_rates": rates}


if __name__ == "__main__":
    print(json.dumps({"classification": "Offline source coverage and venue aggregates only",
                      "origins": [run_origin(p, s) for p, s in ((GW13, SHA13), (GW14, SHA14))]},
                     sort_keys=True, separators=(",", ":")))
