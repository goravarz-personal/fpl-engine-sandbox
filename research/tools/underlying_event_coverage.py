"""Audit direct underlying-event inputs for position-specific research."""

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import json

from fpl_engine.forecast import before_deadline, forecast
from fpl_engine.usage_inputs import usage_labels
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage

FIELDS = ("expected_goals", "expected_assists", "goals_scored", "assists",
          "clean_sheets", "saves", "defensive_contribution", "bonus", "minutes", "starts")


def explicit_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() and number >= 0 else None


def goal_replacement_summary(snapshot, verified_goals):
    """Replace the goal-point component only, with the same checked form sample."""
    recent = defaultdict(lambda: defaultdict(list))
    for row in snapshot.history:
        if row.week >= snapshot.week or not before_deadline(row.available_at, snapshot.deadline):
            continue
        recent[row.player_id][row.week].append(row)
    baseline = forecast(
        start_week=snapshot.week, deadline=snapshot.deadline,
        players_captured_at=snapshot.players_captured_at, fixtures_captured_at=snapshot.fixtures_captured_at,
        players=snapshot.players, fixtures=snapshot.fixtures, covered_weeks=snapshot.covered_weeks,
        history=snapshot.history, forecast_weeks=1, gameweek_form="recent_five",
    )
    goal_points = {"GK": 10, "DEF": 6, "MID": 5, "FWD": 4}
    target_clubs = {club for match in snapshot.fixtures if match.week == snapshot.week
                    for club in (match.home, match.away)}
    by_role = defaultdict(list)
    for item in baseline:
        player = item.player
        weeks = recent[player.player_id]
        selected = [weeks[week] for week in sorted(weeks)[-5:]]
        if not selected or player.club not in target_clubs or item.weekly_points[0] is None:
            continue
        rows = [row for week in selected for row in week]
        appeared = [row for row in rows if row.appeared is True]
        if (not appeared or any(row.appeared is None for row in rows)
                or any((row.player_id, row.fixture_id) not in verified_goals for row in appeared)):
            continue
        delta = sum(verified_goals[row.player_id, row.fixture_id] for row in appeared)
        delta *= goal_points[player.position] / Decimal(len(selected))
        by_role[player.position].append(delta)
    return {
        role: {"joined_players": len(deltas), "changed_players": sum(value != 0 for value in deltas),
               "mean_gw_points_change": float(sum(deltas) / len(deltas)),
               "maximum_absolute_gw_change": float(max(map(abs, deltas)))}
        for role, deltas in sorted(by_role.items())
    }


def audit(path, digest):
    snapshot, captures = read_input_archive(path, digest)
    labels = {(r.player_id, r.fixture_id): r for r in usage_labels(snapshot, captures)}
    players = {p.player_id: p for p in snapshot.players}
    counts = Counter((club, f.week) for f in snapshot.fixtures for club in (f.home, f.away))
    appearances = {}
    context_coverage(snapshot, json.loads(captures["raw_bootstrap"][0]), appearances=appearances)
    verified_goals = {}
    groups = defaultdict(Counter)
    totals = defaultdict(Counter)
    for key, (payload, _) in captures.items():
        if not key.startswith("raw_event_"):
            continue
        week = int(key.removeprefix("raw_event_"))
        for row in json.loads(payload)["elements"]:
            explanations = row["explain"]
            if row["id"] not in players or len(explanations) != 1:
                continue
            player = players[row["id"]]
            label = labels.get((row["id"], explanations[0]["fixture"]))
            if label is None or not label.minutes or counts[player.club, week] != 1:
                continue
            sources = appearances.get((label.player_id, label.fixture_id), ())
            xg = explicit_number(row["stats"].get("expected_goals"))
            goals = explicit_number(row["stats"].get("goals_scored"))
            if len(sources) == 1 and sources[0][0] == player.club and xg is not None and goals is not None:
                verified_goals[label.player_id, label.fixture_id] = xg - goals
            role = player.position
            groups[role]["positive_minutes_rows"] += 1
            for field in FIELDS:
                value = explicit_number(row["stats"].get(field))
                groups[role][field] += value is not None
                if value is not None:
                    totals[role][field] += value
    return {"origin": snapshot.week, "source_sha256": digest,
            "goal_component_counterfactual": goal_replacement_summary(snapshot, verified_goals),
            "events": {role: {"coverage": dict(values), "sum": dict(
                (key, str(value)) for key, value in sorted(totals[role].items()))}
                for role, values in sorted(groups.items())}}


if __name__ == "__main__":
    print(json.dumps({"classification": "Prior completed match evidence only; no held-out outcomes",
                      "origins": [audit(GW13, SHA13), audit(GW14, SHA14)]}, indent=2, sort_keys=True))
