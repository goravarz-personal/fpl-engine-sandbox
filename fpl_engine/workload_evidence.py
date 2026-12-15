"""Deadline-bound joins for separately sourced cross-competition appearances."""

from collections import defaultdict
from datetime import datetime, timedelta
from itertools import pairwise

from fpl_engine.forecast import before_deadline

COMPETITIONS = frozenset(("domestic_cup", "europe", "international"))


def dated(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Workload evidence requires an explicit UTC offset")
    return stamp


def read_bundle(receipt, snapshot, member):
    payload, evidence = receipt
    data = evidence.read(payload, snapshot.deadline)
    if data["season"] != snapshot.season:
        raise ValueError("Cross-competition evidence season mismatch")
    return data[member], evidence.captured_at


def unique_index(rows, fields):
    index = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if any(not part for part in key) or key in index:
            raise ValueError("Missing or ambiguous cross-competition identity")
        index[key] = row
    return index


def workload_features(snapshot, fixtures_receipt, appearances_receipt, identity_receipt):
    """Return positive observed workload for active deadline players.

    Fixtures and appearances use stable provider IDs. The separate bridge
    binds a provider player to FPL identity over a dated interval, with
    explicit support for the provider team named in the appearance.
    No row means unknown, including where observed minutes would be zero.
    """
    fixtures, fixture_capture = read_bundle(fixtures_receipt, snapshot, "fixtures")
    appearances, appearance_capture = read_bundle(appearances_receipt, snapshot, "appearances")
    identities, _ = read_bundle(identity_receipt, snapshot, "bindings")
    fixtures = unique_index(fixtures, ("provider", "fixture_id"))
    unique_index(appearances, ("provider", "fixture_id", "player_id"))
    unique_index(identities, ("provider", "player_id", "provider_team_id", "effective_from"))

    by_player = defaultdict(list)
    for row in identities:
        start = dated(row["effective_from"])
        end = dated(row["effective_until"]) if row.get("effective_until") else None
        if (type(row["fpl_id"]) is not int or row["fpl_id"] < 1
                or not row["provider_team_id"] or not row["identity_reference"]
                or end is not None and not before_deadline(start, end)):
            raise ValueError("Invalid cross-provider identity binding")
        by_player[row["provider"], row["player_id"]].append((start, end, row))

    observed = defaultdict(list)
    for row in appearances:
        fixture = fixtures.get((row["provider"], row["fixture_id"]))
        if fixture is None:
            raise ValueError("Appearance fixture is absent from the verified provider schedule")
        kickoff, finished = dated(fixture["kickoff_at"]), dated(fixture["finished_at"])
        team_ids = {fixture["home_team_id"], fixture["away_team_id"]}
        if (fixture["competition"] not in COMPETITIONS or len(team_ids) != 2 or not all(team_ids)
                or row["team_id"] not in team_ids or fixture["status"] != "finished"
                or not before_deadline(kickoff, finished)
                or finished > min(fixture_capture, appearance_capture)
                or type(row["minutes"]) is not int or not 1 <= row["minutes"] <= 120):
            raise ValueError("Invalid completed cross-competition appearance")
        active = [binding for start, end, binding in by_player[row["provider"], row["player_id"]]
                  if start <= kickoff and (end is None or kickoff < end)]
        candidates = [binding for binding in active if binding["provider_team_id"] == row["team_id"]]
        if len(candidates) > 1 or len({binding["fpl_id"] for binding in active}) > 1:
            raise ValueError("Overlapping cross-provider identity bindings disagree or are ambiguous")
        if not active:
            continue
        if not candidates:
            raise ValueError("Appearance team disagrees with its identity binding")
        binding, = candidates
        observed[binding["fpl_id"]].append((kickoff, finished, fixture["competition"], row["minutes"]))

    for rows in observed.values():
        by_kickoff = sorted(rows)
        if any(following[0] < prior[1] for prior, following in pairwise(by_kickoff)):
            raise ValueError("Competitive appearances duplicate or overlap")

    result = {}
    for fixture in snapshot.fixtures:
        if fixture.week != snapshot.week or not fixture.kickoff_at:
            continue
        if not before_deadline(snapshot.deadline, fixture.kickoff_at):
            raise ValueError("Workload target must follow the prediction deadline")
        for player in snapshot.players:
            if player.club not in (fixture.home, fixture.away):
                continue
            week = [row for row in observed[player.player_id]
                    if fixture.kickoff_at - timedelta(days=7) <= row[0]]
            if not week:
                continue
            kickoff, finished, _, _ = max(week)
            result[player.player_id, fixture.fixture_id, player.club] = {
                "hours_since_last_kickoff": (fixture.kickoff_at - kickoff).total_seconds() / 3600,
                "hours_since_last_finish": (fixture.kickoff_at - finished).total_seconds() / 3600,
                "observed_minutes_7d": sum(row[3] for row in week),
                "observed_matches_7d": len(week),
                "observed_competitions_7d": sorted({row[2] for row in week}),
            }
    return result
