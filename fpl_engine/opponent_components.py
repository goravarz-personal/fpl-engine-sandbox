"""Offline immediate-GW opponent sensitivity using retained official receipts."""

from collections import defaultdict
from dataclasses import replace
from datetime import datetime
import json
from math import exp
from statistics import mean

from fpl_engine.forecast import before_deadline, forecast
from fpl_engine.input_archive import verify_receipt
from fpl_engine.official import API

VENUE_PRIOR_MATCHES = 5


def checked_scores(snapshot, captures):
    for name, endpoint in (("raw_bootstrap", "bootstrap-static/"), ("raw_fixtures", "fixtures/")):
        payload, receipt = captures[name]
        if receipt.source != API + endpoint:
            raise ValueError("Opponent rates require official FPL sources")
        verify_receipt(name, payload, receipt, snapshot.deadline)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    checked = {event["id"] for event in bootstrap["events"]
               if event["id"] < snapshot.week and event["finished"] and event["data_checked"]}
    schedule = {match.fixture_id: match for match in snapshot.fixtures}
    scores = {}
    for row in json.loads(captures["raw_fixtures"][0]):
        if row["event"] not in checked or row["finished"] is not True:
            continue
        home, away = row["team_h_score"], row["team_a_score"]
        match = schedule[row["id"]]
        if (row["event"], row["team_h"], row["team_a"], datetime.fromisoformat(row["kickoff_time"])) != (
            match.week, match.home, match.away, match.kickoff_at
        ):
            raise ValueError("Score does not match the archived fixture")
        if not before_deadline(match.kickoff_at, snapshot.deadline):
            raise ValueError("Checked score has a future kickoff")
        if row["id"] in scores or any(type(value) is not int or value < 0 for value in (home, away)):
            raise ValueError("Invalid checked fixture score")
        scores[row["id"]] = home, away
    return scores


def component_forecasts(snapshot, captures):
    """Change only recent attacking and clean-sheet points, with a missing-data fallback."""
    baseline = forecast(
        start_week=snapshot.week, deadline=snapshot.deadline,
        players_captured_at=snapshot.players_captured_at, fixtures_captured_at=snapshot.fixtures_captured_at,
        players=snapshot.players, fixtures=snapshot.fixtures, history=snapshot.history,
        covered_weeks=snapshot.covered_weeks, final_week=snapshot.final_week,
        forecast_weeks=1, gameweek_form="recent_five",
    )
    scores = checked_scores(snapshot, captures)
    fixtures = {match.fixture_id: match for match in snapshot.fixtures}
    league, scored, conceded = defaultdict(list), defaultdict(list), defaultdict(list)
    for fixture_id, (home, away) in scores.items():
        match = fixtures[fixture_id]
        for club, venue, goals, against in ((match.home, "home", home, away),
                                            (match.away, "away", away, home)):
            league[venue].append(goals)
            scored[club, venue].append(goals)
            conceded[club, venue].append(against)

    def shrink(values, prior):
        return (sum(values) + VENUE_PRIOR_MATCHES * prior) / (len(values) + VENUE_PRIOR_MATCHES)

    factors = {}
    for match in snapshot.fixtures:
        if match.week != snapshot.week or not league["home"] or not league["away"]:
            continue
        for club, opponent, venue, reverse in ((match.home, match.away, "home", "away"),
                                               (match.away, match.home, "away", "home")):
            league_for, league_against = mean(league[venue]), mean(league[reverse])
            if not all((league_for, scored[club, venue], conceded[club, venue],
                        scored[opponent, reverse], conceded[opponent, reverse])):
                continue
            attack = shrink(scored[club, venue], league_for)
            defense = shrink(conceded[club, venue], league_against)
            opponent_attack = shrink(scored[opponent, reverse], league_against)
            factors[club] = (shrink(conceded[opponent, reverse], league_for) / league_for,
                             exp(defense * (1 - opponent_attack / league_against))
                             if league_against else 1.0,
                             attack * shrink(conceded[opponent, reverse], league_for) / league_for)

    players = {item.player_id: item for item in snapshot.players}
    components = defaultdict(dict)
    opponent_history = defaultdict(set)
    goals_points = {"GK": 10, "DEF": 6, "MID": 5, "FWD": 4}
    for row in snapshot.history:
        if row.week >= snapshot.week or not before_deadline(row.available_at, snapshot.deadline):
            continue
        player = players[row.player_id]
        match = fixtures[row.fixture_id]
        if match.week != row.week:
            raise ValueError("Player history does not match the official fixture round")
        # Keep missing or ambiguous recent history visible, even when no component is usable.
        if (row.fixture_id not in scores or player.club not in (match.home, match.away)
                or not row.events or row.week in components[row.player_id]):
            components[row.player_id][row.week] = None
            continue
        events = row.events
        components[row.player_id][row.week] = (
            events.get("goals_scored", 0) * goals_points[player.position] + events.get("assists", 0) * 3,
            events.get("clean_sheets", 0) * (4 if player.position in ("GK", "DEF") else
                                             1 if player.position == "MID" else 0),
        )
        opponent = match.away if player.club == match.home else match.home
        if row.appeared:
            opponent_history[player.player_id].add(opponent)

    comparison = []
    for item in baseline:
        player = item.player
        base = item.weekly_points[0]
        by_week = components[player.player_id]
        latest = [by_week[week] for week in sorted(by_week)[-5:]]
        delta = 0.0
        if base is not None and factors.get(player.club) and latest and all(x is not None for x in latest):
            attacking, clean_sheet = map(mean, zip(*latest))
            attack_factor, clean_factor, _ = factors[player.club]
            delta = attacking * (attack_factor - 1) + clean_sheet * (clean_factor - 1)
        if delta:
            item = replace(item, weekly_points=(base + delta,))
        comparison.append(item)
    return baseline, tuple(comparison), scores, factors, opponent_history
