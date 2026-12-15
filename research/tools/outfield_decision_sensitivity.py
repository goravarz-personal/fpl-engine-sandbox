"""Compare outfield component decisions under one retained official market."""

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.availability import operational_availability
from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import forecast, limit_to_club_games
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.opponent_components import component_forecasts
from fpl_engine.recommend import rules_from
from fpl_engine.transfers import optimize
from fpl_engine.usage_inputs import usage_labels
from fpl_engine.minutes import counts
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.minutes_decision_replay import estimate
from research.tools.position_event_forecasts import run_origin


def complete_week(fixtures, expected_ids):
    """A short club cap cannot masquerade as a completed Gameweek forecast."""
    if len(fixtures) != len(expected_ids) or {row["fixture_id"] for row in fixtures} != expected_ids:
        return None
    values = [row.get("total_points") for row in fixtures]
    return sum(values) if all(value is not None for value in values) else None


def _slot_points(matches, total, rows):
    """Publish a fixture-native split only when complete and reconciled."""
    if total is None or not matches or any(f.kickoff_at is None for f in matches):
        return {}
    if len(matches) == 1:
        return {matches[0].fixture_id: total}
    expected = {f.fixture_id for f in matches}
    if any(type(row.get("total_points")) not in (int, float)
           or not isfinite(row["total_points"]) for row in rows):
        return {}
    fixture_total = complete_week(rows, expected)
    if fixture_total is None or not isclose(fixture_total, total, rel_tol=0, abs_tol=1e-9):
        return {}
    return {row["fixture_id"]: row["total_points"] for row in rows}


def fixture_vectors(snapshot, points, *, native=None):
    """Align slots to the calendar and export only reconciled native splits."""
    native = native or {}
    calendar = defaultdict(list)
    for fixture in snapshot.fixtures:
        if snapshot.week <= fixture.week < snapshot.week + 5:
            for club in (fixture.home, fixture.away):
                calendar[club, fixture.week].append(fixture)
    result = {}
    for player in snapshot.players:
        pid = player.player_id
        slots = []
        elapsed = 0
        for offset in range(5):
            week = snapshot.week + offset
            matches = sorted(calendar[player.club, week], key=lambda f: f.fixture_id)
            covered = week in snapshot.covered_weeks
            full_slot = offset == 0 or elapsed + len(matches) <= 5
            elapsed += len(matches)
            split = {
                name: _slot_points(matches, vector[pid][offset], [
                    row for row in native.get(name, {}).get(pid, ()) if row["week"] == week
                ]) if covered and full_slot else {}
                for name, vector in points.items()
            }
            slots.append({
                "week": week, "calendar_covered": covered,
                "fixtures": [{
                    "fixture_id": f.fixture_id,
                    "kickoff": f.kickoff_at.isoformat() if f.kickoff_at else None,
                    "venue": "home" if f.home == player.club else "away",
                    "opponent": f.away if f.home == player.club else f.home,
                    "points": {name: per_fixture.get(f.fixture_id)
                               for name, per_fixture in split.items()},
                } for f in matches],
            })
        result[pid] = slots
    return result


def minutes_projection(snapshot, receipts, baseline):
    rows = usage_labels(snapshot, receipts)
    players = {p.player_id: p for p in snapshot.players}
    by_role, by_player = {}, {}
    for row in rows:
        pair = row.starts, row.minutes
        by_role.setdefault(players[row.player_id].position, []).append(pair)
        by_player.setdefault(row.player_id, []).append(row)
    position_prior = {k: counts(v) for k, v in by_role.items()}
    result = {}
    for item in baseline:
        player = item.player
        pid, role = player.player_id, player.position
        recent = by_player.get(pid, [])
        moments = [(r.starts, r.minutes) for r in recent]
        base = item.weekly_points[0]
        minutes = sum(r.minutes for r in recent[-5:])
        if not minutes or base is None:
            result[pid] = base
            continue
        _, long = estimate(moments[-3:], moments[-10:-3], position_prior[role])
        points = sum(r.points for r in recent[-5:])
        result[pid] = .8 * base + .2 * long.expected_minutes * points / minutes
    return result


def run(*, common_tail=False, full_vectors=False, source=GW14, digest=SHA14, settings=None, profile=None):
    snapshot, receipts = read_input_archive(source, digest)
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    if settings is None:
        settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    if profile is None:
        profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    if settings["current_gameweek"] != snapshot.week or profile["season"] != snapshot.season:
        raise ValueError("Resources and season rules must match the source origin")
    rules = rules_from(profile, bootstrap)
    state, _ = manual_state(settings, rules, snapshot.week)
    event_report = run_origin(source, digest, score_outfield=True)
    baseline, opponent, *_ = component_forecasts(snapshot, receipts)
    priors = minutes_projection(snapshot, receipts, baseline)
    counts = Counter((club, f.week) for f in snapshot.fixtures for club in (f.home, f.away))
    # This archived comparison has exactly one fixture per club per week.
    if not full_vectors and any(counts[p.club, week] != 1 for p in snapshot.players
                                for week in range(snapshot.week, snapshot.week + 5)):
        raise ValueError("Archived decision comparison requires common full calendar coverage")
    rolling = limit_to_club_games(forecast(
        start_week=snapshot.week, deadline=snapshot.deadline,
        players_captured_at=snapshot.players_captured_at, fixtures_captured_at=snapshot.fixtures_captured_at,
        players=snapshot.players, fixtures=snapshot.fixtures, history=snapshot.history,
        covered_weeks=snapshot.covered_weeks, forecast_weeks=5,
    ), snapshot.fixtures, snapshot.week, 5)
    # Preserve the champion rate where an experimental component is missing.
    # The outfield-only arm keeps the same goalkeeper forecasts.
    benchmark = {r.player.player_id:r.weekly_points[0] for r in opponent}
    vectors = {name: [] for name in ("recent_five", "longer_minutes", "opponent", "outfield")}
    calendar = defaultdict(set)
    for fixture in snapshot.fixtures:
        for club in (fixture.home, fixture.away):
            calendar[club, fixture.week].add(fixture.fixture_id)
    forecasts_by_player, native_outfield = {}, {}
    for item, prior in zip(rolling, baseline, strict=True):
        player = item.player
        pid = player.player_id
        scores = (prior.weekly_points[0], *item.weekly_points[1:])
        forecasts_by_player[pid] = fixture_rows = event_report["vectors"][pid].get("outfield_fixtures", [])
        fixture_scores = []
        native_outfield[pid] = []
        elapsed = 0
        for offset, score in enumerate(scores):
            week = snapshot.week + offset
            rows = [row for row in fixture_rows if row["week"] == week]
            fixture_ids = calendar[player.club, week]
            within_cap = offset == 0 or elapsed + len(fixture_ids) <= 5
            elapsed += len(fixture_ids)
            modeled = complete_week(rows, fixture_ids) if within_cap else None
            if modeled is None or (common_tail and offset) or week not in snapshot.covered_weeks:
                fixture_scores.append(score)
            else:
                fixture_scores.append(modeled)
                native_outfield[pid].extend(rows)
        for key, vector in (("recent_five", scores), ("longer_minutes", (priors[pid], *scores[1:])),
                            ("opponent", (benchmark[pid], *scores[1:])), ("outfield", tuple(fixture_scores))):
            vectors[key].append(replace(item, weekly_points=vector))
    values = {name: operational_availability(rows, snapshot, bootstrap,
                receipts["raw_bootstrap"][1].available_at, 5)[0] for name, rows in vectors.items()}
    points = {name: {r.player.player_id:r.weekly_points for r in rows} for name,rows in values.items()}
    positions = {p.player_id: p.position for p in snapshot.players}
    decisions = {}
    for horizon in (1, 3, 5):
        options = {}
        for name, rows in values.items():
            modes = [("hold", 0), ("free", state.free_transfers)]
            if horizon in (3, 5) and name in {"recent_five", "outfield"}:
                modes.append(("allow_one_hit", state.free_transfers + 1))
            for mode, limit in modes:
                move = optimize(rows, state, horizon, max_transfers=limit, include_captain=True,
                                free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
                xi = move.weekly_lineups[0]
                captain, vice = select_captains(xi, rows, snapshot)
                bench = sorted(dict(move.state.purchase_prices).keys() - set(xi),
                               key=lambda p: (positions[p] != "GK",
                                              points[name][p][0] is None, -(points[name][p][0] or 0), p))
                scores = {}
                for key, vector in points.items():
                    immediate = [vector[p][0] for p in (*xi, captain)]
                    scores[key] = sum(immediate) - move.hit_points if None not in immediate else None
                rolling_scores = {}
                for key, vector in points.items():
                    values_for_xi = [vector[p][week] for week, lineup in enumerate(move.weekly_lineups)
                                     for p in lineup]
                    rolling_scores[key] = (sum(values_for_xi) + vector[captain][0] - move.hit_points
                                           if None not in values_for_xi and vector[captain][0] is not None else None)
                options[f"{name}_{mode}"] = {"xi":xi, "captain":captain, "vice":vice,"bench":bench,
                    "in":move.incoming,"out":move.outgoing,"bank_tenths":move.state.bank_tenths,
                    "free_transfers":move.state.free_transfers,"hits":move.hit_points,
                    "cross_scores_gw14":scores, "cross_scores_horizon":rolling_scores,
                    "weekly_xi":move.weekly_lineups,"objective":move.net_expected_points}
        decisions[horizon] = options
    scored = [row for items in forecasts_by_player.values() for row in items if row.get("total_points") is not None]
    common = [pid for pid, rows in forecasts_by_player.items()
              if any(r["week"] == snapshot.week and r.get("total_points") is not None for r in rows)
              and all(points[name][pid][0] is not None for name in points)]
    comparability = {"horizon_control": "Same fixture calendar and common Recent Five tail after GW14",
                     "held_outcome_status": "No checked result admitted"} if common_tail else {}
    if full_vectors:
        minutes = forecast_usage(snapshot, usage_labels(snapshot, receipts))
        comparability.update(full_vectors=points, fixture_components=forecasts_by_player,
                             fixture_vectors=fixture_vectors(snapshot, points, native={"outfield": native_outfield}),
                             target_usage=[{"player_id": pid, "fixture": fid, "models": result}
                                           for (pid, fid), result in sorted(minutes.items())],
                             candidate_pool=[dict(player_id=p.player_id, club=p.club, position=p.position,
                                                  price_tenths=p.price_tenths, buyable=p.buyable,
                                                  official_next_chance=p.next_availability)
                                             for p in snapshot.players],
                             week=snapshot.week, season=snapshot.season, deadline=snapshot.deadline.isoformat())
    return {"classification":"Projection sensitivity only; fixed squad after first action",
            **comparability,
            "scored_fixture_rows": len(scored), "common_eligible_scored_players": len(common),
            "common_player_mean_gw14": {name: mean(vector[pid][0] for pid in common)
                                       for name, vector in points.items()},
            "source_sha256":digest, "outfield_players":sum(bool(v) for v in forecasts_by_player.values()),
            "decisions":decisions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--common-tail", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(common_tail=args.common_tail), sort_keys=True, separators=(",", ":")))
