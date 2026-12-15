"""Normalize version-one checked player outcomes against a frozen fixture calendar."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json

from fpl_engine.event_training import fixture_event_values
from fpl_engine.forecast import before_deadline
from fpl_engine.official import API, check_finalized_event
from fpl_engine.scoring import Outcome


@dataclass(frozen=True)
class FixtureOutcomes:
    players: dict[int, Outcome]
    minutes: dict[int, int]
    excluded: dict[int, str]


def checked_fixture_outcomes(snapshot, receipts, *, audit_same_round_kickoff_revision=False):
    """Require complete identity and fixture scoring for every admitted player."""
    endpoints = {"bootstrap": "bootstrap-static/", "fixtures": "fixtures/",
                 "event": f"event/{snapshot.week}/live/"}
    bodies = {}
    for key, endpoint in endpoints.items():
        payload, evidence = receipts[key]
        if (evidence.source != API + endpoint or evidence.digest != sha256(payload).hexdigest()
                or not before_deadline(snapshot.deadline, evidence.captured_at)
                or not before_deadline(snapshot.deadline, evidence.available_at)
                or evidence.available_at < evidence.captured_at):
            raise ValueError(f"Invalid postdeadline {key} receipt")
        bodies[key] = json.loads(payload)
    check_finalized_event({"season": snapshot.season, "week": snapshot.week,
                           "deadline": snapshot.deadline.isoformat()}, receipts["bootstrap"][0])
    checked_at = min(evidence.available_at for _, evidence in receipts.values())
    frozen, actual = defaultdict(dict), defaultdict(dict)
    for entry in snapshot.fixtures:
        if entry.week == snapshot.week:
            for club in (entry.home, entry.away):
                frozen[club][entry.fixture_id] = entry.home, entry.away, entry.kickoff_at
    unfinished = set()
    seen = set()
    for row in bodies["fixtures"]:
        if row["event"] == snapshot.week:
            if row["id"] in seen:
                raise ValueError("Duplicate official fixture identity")
            seen.add(row["id"])
            kickoff = datetime.fromisoformat(row["kickoff_time"]) if row["kickoff_time"] else None
            for club in (row["team_h"], row["team_a"]):
                actual[club][row["id"]] = row["team_h"], row["team_a"], kickoff
                if row["finished"] is not True or kickoff is None or not before_deadline(kickoff, checked_at):
                    unfinished.add(club)

    market = {row["id"]: row["team"] for row in bodies["bootstrap"]["elements"]}
    events = {}
    for row in bodies["event"]["elements"]:
        if row["id"] in events:
            raise ValueError("Duplicate official outcome identity")
        events[row["id"]] = row

    def equivalent(club):
        before, after = frozen[club], actual[club]
        if before == after:
            return True
        if not audit_same_round_kickoff_revision or before.keys() != after.keys():
            return False
        return all(original[:2] == after[fid][:2] and original[2] is not None
                   and after[fid][2] is not None
                   and before_deadline(snapshot.deadline, original[2])
                   and before_deadline(snapshot.deadline, after[fid][2])
                   for fid, original in before.items())

    players, minutes, excluded = {}, {}, {}
    for player in snapshot.players:
        pid, club = player.player_id, player.club
        row = events.get(pid)
        if market.get(pid) != club:
            excluded[pid] = "unverified_player_club"
        elif club in unfinished or not equivalent(club):
            excluded[pid] = "fixture_assignment_changed_or_unfinished"
        elif snapshot.week not in snapshot.covered_weeks:
            excluded[pid] = "unknown_calendar"
        elif not frozen[club]:
            players[pid] = Outcome(player.position, 0, False)
            minutes[pid] = 0
        elif row is None:
            excluded[pid] = "missing_event_row"
        else:
            explanations = {entry["fixture"]: entry for entry in row["explain"]}
            if len(explanations) != len(row["explain"]) or explanations.keys() != frozen[club].keys():
                excluded[pid] = "incomplete_fixture_breakdown"
                continue
            details = [fixture_event_values(row, x, single_club_fixture=len(explanations) == 1)
                       for x in explanations.values()]
            if any(type(x.get("minutes")) is not int or not 0 <= x["minutes"] <= 90 for x in details):
                excluded[pid] = "missing_fixture_minutes"
                continue
            pts = sum(stat["points"] for fixture in explanations.values() for stat in fixture["stats"])
            if pts != row["stats"].get("total_points"):
                excluded[pid] = "unreconciled_fixture_points"
                continue
            minutes[pid] = sum(x["minutes"] for x in details)
            appeared = any(x.get(key, 0) > 0 for x in details for key in ("minutes", "yellow_cards", "red_cards"))
            players[pid] = Outcome(player.position, pts, appeared)
    return FixtureOutcomes(players, minutes, excluded)
