"""Produce a coverage and projected-ranking audit without opening outcome data."""
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.captaincy import select_captains
from fpl_engine.context_inputs import load_context
from fpl_engine.football import official_fixture_load
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.opponent_components import component_forecasts
from fpl_engine.recommend import rules_from
from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.transfers import optimize
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14


def observed_penalties(events, fixture, players_by_code, team_codes, received):
    """Bind named converted penalties to official teams and eligible player IDs."""
    for side, club in (("homeTeam", fixture.home), ("awayTeam", fixture.away)):
        team = events[side]
        if int(team["id"]) != team_codes[club]:
            raise ValueError("Provider event team does not match official fixture")
        for event in team.get("goals", ()):
            if event["goalType"] != "Penalty":
                continue
            occurred = datetime.strptime(event["timestamp"], "%Y%m%dT%H%M%S%z")
            if occurred < fixture.kickoff_at or not before_deadline(occurred, received):
                raise ValueError("Converted penalty time is incompatible with its receipt")
            player = players_by_code.get(int(event["playerId"]))
            yield {
                "fixture_id": fixture.fixture_id, "club": club, "occurred_at": occurred.isoformat(),
                "received_at": received.isoformat(),
                "player_id": player["id"] if player and player["team"] == club else None,
                "rank_at_later_bootstrap": player["penalties_order"]
                if player and player["team"] == club else None,
            }


def context_archive_sources(additional=()):
    """Bind optional historical provider bundles to independently supplied digests."""
    sources = {group: (Path("experiments/context") / group / "captures.zip", None)
               for group in ("gw9-gw11", "gw12-batch")}
    for name, path, digest in additional:
        if not name or name in sources or len(digest) != 64:
            raise ValueError("Use a unique context archive name and exact SHA-256")
        sources[name] = path, digest
    return sources


def context_coverage(snapshot, bootstrap, *, appearances=None, team_reports=None,
                     match_squads=None, additional_archives=()):
    fixtures = {row.fixture_id: row for row in snapshot.fixtures}
    records = defaultdict(list)
    digests = {}
    converted_penalties = []
    players_by_code = {row["code"]: row for row in bootstrap["elements"]}
    team_codes = {row["id"]: row["code"] for row in bootstrap["teams"]}
    seen_fixtures = set()
    for group, (path, trusted_digest) in context_archive_sources(additional_archives).items():
        body = path.read_bytes()
        digests[group] = sha256(body).hexdigest()
        if trusted_digest is not None and digests[group] != trusted_digest:
            raise ValueError("Structured context archive SHA-256 mismatch")
        with ZipFile(BytesIO(body)) as archive:
            for member in sorted(name for name in archive.namelist() if name.endswith("/evidence.json")):
                prefix = member.removesuffix("evidence.json")
                item = json.loads(archive.read(member))
                received = datetime.fromisoformat(item["available_at"])
                if not before_deadline(received, snapshot.deadline):
                    continue
                fixture_id = item["mapping"]["fixture_id"]
                fixture = fixtures.get(fixture_id)
                if fixture is None:
                    raise ValueError("Structured source fixture missing from official calendar")
                if fixture_id in seen_fixtures:
                    raise ValueError("Duplicate structured context fixture")
                seen_fixtures.add(fixture_id)
                if fixture.week >= snapshot.week or fixture.finished is not True:
                    raise ValueError("Expected context for a completed prior fixture")
                code = item["mapping"]["provider_match_code"]
                host = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
                endpoints = {"match": f"v2/matches/{code}", "events": f"v1/matches/{code}/events",
                             "lineups": f"v3/matches/{code}/lineups"}
                for key, endpoint in endpoints.items():
                    receipt = item["receipts"][key]
                    receipt_at = datetime.fromisoformat(receipt["received_at"])
                    if (receipt["source"] != f"{host}/{endpoint}"
                            or fixture.kickoff_at is None or not before_deadline(fixture.kickoff_at, receipt_at)
                            or receipt_at > received
                            or sha256(archive.read(f"{prefix}{key}.json")).hexdigest() != receipt["sha256"]):
                        raise ValueError("Structured source receipt did not match")
                evidence = CaptureEvidence(item["receipts"]["match"]["source"], str(code),
                                           item["context_sha256"], received, received,
                                           "Retained structured provider receipts")
                context = load_context(archive.read(prefix + "context.json"), evidence,
                                       season=snapshot.season, deadline=snapshot.deadline)
                if {(row.fixture_id, row.club, row.opponent, row.kickoff) for row in context.reports} != {
                    (fixture_id, fixture.home, fixture.away, fixture.kickoff_at),
                    (fixture_id, fixture.away, fixture.home, fixture.kickoff_at),
                } or len(context.reports) != 2:
                    raise ValueError("Normalized reports do not match official fixture")
                if match_squads is not None:
                    sheets = json.loads(archive.read(prefix + "lineups.json"))
                    sides = {}
                    for side, club in (("home", fixture.home), ("away", fixture.away)):
                        sheet = sheets[f"{side}_team"]
                        if int(sheet["teamId"]) != team_codes[club]:
                            raise ValueError("Structured match squad does not match the official club")
                        for player in sheet["players"]:
                            mapped = players_by_code.get(int(player["id"]))
                            if mapped is not None:
                                sides.setdefault(mapped["id"], set()).add(club)
                    if fixture_id in match_squads:
                        raise ValueError("Duplicate structured match squad")
                    match_squads[fixture_id] = sides
                if team_reports is not None:
                    team_reports.extend(context.reports)
                for row in context.reports:
                    records[row.club].append(row)
                    if appearances is not None:
                        for player_id, minutes in row.player_minutes:
                            if minutes > 0:
                                appearances.setdefault((player_id, fixture_id), []).append(
                                    (row.club, context.available_at)
                                )
                converted_penalties.extend(observed_penalties(
                    json.loads(archive.read(prefix + "events.json")), fixture,
                    players_by_code, team_codes,
                    datetime.fromisoformat(item["receipts"]["events"]["received_at"]),
                ))
    pairs = [(a, b) for reports in records.values()
             for a, b in zip(sorted(reports, key=lambda r: r.kickoff),
                             sorted(reports, key=lambda r: r.kickoff)[1:])]
    return {
        "converted_penalties": converted_penalties,
        "archive_sha256": digests, "team_reports": sum(map(len, records.values())), "clubs": len(records),
        "reports_with_eleven_starters": sum(len(row.starters) == 11 for rs in records.values() for row in rs),
        "observed_formations": dict(sorted(Counter(row.formation for rs in records.values() for row in rs).items())),
        "consecutive_same_manager_reports": sum(a.manager == b.manager for a, b in pairs),
        "same_manager_formation_changes": sum(a.manager == b.manager and a.formation != b.formation for a, b in pairs),
        "same_manager_starter_changes": sum(a.manager == b.manager and a.starters != b.starters for a, b in pairs),
    }


def compare_decisions(snapshot, bootstrap, baseline, challenger):
    squad = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    if squad["current_gameweek"] != snapshot.week:
        return None
    rules = rules_from(profile, bootstrap)
    state, _ = manual_state(squad, rules, snapshot.week)
    forecasts = {"recent_five": baseline, "opponent_components": challenger}
    points = {name: {item.player.player_id: item.weekly_points[0] for item in values}
              for name, values in forecasts.items()}
    comparisons = {}
    for name, values in forecasts.items():
        comparisons[name] = {}
        for limit in (0, state.free_transfers):
            move = optimize(values, state, 1, max_transfers=limit, include_captain=True,
                            free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
            xi, = move.weekly_lineups
            captain, vice = select_captains(xi, values, snapshot)
            remaining = set(dict(move.state.purchase_prices)) - set(xi)
            bench = sorted(remaining, key=lambda p: (points[name][p] is None, -(points[name][p] or 0), p))
            comparisons[name]["hold" if limit == 0 else "free_allowed"] = {
                "in": move.incoming, "out": move.outgoing, "xi": xi,
                "captain": captain, "vice": vice, "bench": bench,
                "ending_bank_tenths": move.state.bank_tenths,
                "hits": move.hit_points,
                "projected_net_without_fallback": {
                    key: sum(model[p] for p in xi) + model[captain] - move.hit_points
                    for key, model in points.items()},
            }
    return {"initial_bank_tenths": state.bank_tenths, "initial_free_transfers": state.free_transfers,
            "policies": comparisons}


def audit(path, digest):
    snapshot, receipts = read_input_archive(path, digest)
    baseline, challenger, scores, factors, history = component_forecasts(snapshot, receipts)
    by_role = defaultdict(list)
    for a, b in zip(baseline, challenger):
        if a.weekly_points[0] is not None:
            by_role[a.player.position].append((a.player.player_id, a.weekly_points[0], b.weekly_points[0]))
    summary = {}
    for role, values in sorted(by_role.items()):
        def top(column):
            return [row[0] for row in sorted(values, key=lambda row: (-row[column], row[0]))[:5]]
        summary[role] = {"forecasts": len(values), "changed": sum(a != b for _, a, b in values),
                         "top_five_recent": top(1), "top_five_components": top(2),
                         "max_absolute_change": max(abs(a-b) for _, a, b in values)}
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    opponents = {club: other for row in snapshot.fixtures if row.week == snapshot.week
                 for club, other in ((row.home, row.away), (row.away, row.home))}
    rest = {club: official_fixture_load(snapshot, club) for club in opponents}
    return {"week": snapshot.week, "source_sha256": digest, "checked_scores": len(scores),
            "clubs_with_adjustment": len(factors), "roles": summary,
            "venue_adjusted_team_goal_rates": {club: rates[2] for club, rates in sorted(factors.items())},
            "players_with_prior_appearance_against_next_opponent": sum(
                opponents.get(p.club) in history.get(p.player_id, ()) for p in snapshot.players),
            "roles_with_official_ranked_players": {
                role: sum(row[f"{role}_order"] is not None for row in bootstrap["elements"])
                for role in ("penalties", "direct_freekicks", "corners_and_indirect_freekicks")},
            "clubs_with_league_rest": sum(hours is not None for hours, _ in rest.values()),
            "clubs_with_next_seven_day_count": sum(count is not None for _, count in rest.values()),
            "official_context": context_coverage(snapshot, bootstrap),
            "hypothetical_same_resource_decisions": compare_decisions(snapshot, bootstrap, baseline, challenger)}


if __name__ == "__main__":
    print(json.dumps({"classification": "Archived predeadline predictor sensitivity; no outcome evaluation",
                      "origins": [audit(GW13, SHA13), audit(GW14, SHA14)]}, indent=2))
