"""Compare opponent exposure models using checked, receipt-bound archives."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from math import exp
from pathlib import Path
from statistics import mean

from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import before_deadline, forecast, limit_to_club_games
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.opponent_components import VENUE_PRIOR_MATCHES, component_forecasts
from fpl_engine.recommend import rules_from
from fpl_engine.transfers import optimize
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_attribution import affordable_swaps
from research.tools.opponent_components import context_coverage


def exposure_ratio(upcoming, past):
    """Shrink the historical exposure denominator toward the upcoming value."""
    return upcoming * (len(past) + VENUE_PRIOR_MATCHES) / (
        sum(past) + VENUE_PRIOR_MATCHES * upcoming
    )


def common_adjustments(snapshot, baseline, scores, appearances):
    fixtures = {row.fixture_id: row for row in snapshot.fixtures}
    players = {row.player.player_id: row.player for row in baseline}
    history = defaultdict(list)
    coverage = Counter()
    clubs = {}
    for row in snapshot.history:
        if row.week >= snapshot.week or not before_deadline(row.available_at, snapshot.deadline):
            continue
        history[row.player_id].append(row)
        if not row.appeared:
            continue
        coverage["eligible_appearance_rows"] += 1
        fixture = fixtures.get(row.fixture_id)
        if fixture is None or fixture.week != row.week or row.fixture_id not in scores:
            continue
        coverage["checked_fixture_rows"] += 1
        sources = appearances.get((row.player_id, row.fixture_id), ())
        if len(sources) == 1:
            club, received = sources[0]
            if club in (fixture.home, fixture.away) and before_deadline(received, snapshot.deadline):
                clubs[row.player_id, row.fixture_id] = club
                coverage["verified_club_opponent_venue_and_receipt_rows"] += 1
                coverage["verified_home_rows" if club == fixture.home else "verified_away_rows"] += 1

    # Fit the same venue rates for past and upcoming exposure outside the
    # recent-form window so the outcome being adjusted cannot set its own factor.
    window = sorted({row.week for rows in history.values() for row in rows})[-5:]
    cutoff = min(window, default=snapshot.week)
    league, attack, defense = defaultdict(list), defaultdict(list), defaultdict(list)
    upcoming = {}
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            upcoming[fixture.home] = fixture
            upcoming[fixture.away] = fixture
        if fixture.fixture_id not in scores or fixture.week >= cutoff:
            continue
        home, away = scores[fixture.fixture_id]
        for club, venue, scored, conceded in ((fixture.home, "home", home, away),
                                             (fixture.away, "away", away, home)):
            league[venue].append(scored)
            attack[club, venue].append(scored)
            defense[club, venue].append(conceded)
        coverage["team_rate_training_fixtures"] += 1

    def rates(fixture, club):
        opponent = fixture.away if club == fixture.home else fixture.home
        venue, other = ("home", "away") if club == fixture.home else ("away", "home")
        allowed, scored = defense[opponent, other], attack[opponent, other]
        if not (allowed and scored and league[venue] and league[other]):
            return None

        def shrink(values, prior):
            return (sum(values) + VENUE_PRIOR_MATCHES * mean(prior)) / (
                len(values) + VENUE_PRIOR_MATCHES
            )

        return shrink(allowed, league[venue]), exp(-shrink(scored, league[other]))

    neutral_results, centered_results = [], []
    goal_points = {"GK": 10, "DEF": 6, "MID": 5, "FWD": 4}
    clean_points = {"GK": 4, "DEF": 4, "MID": 1, "FWD": 0}
    for original in baseline:
        player = players[original.player.player_id]
        recent = history[player.player_id]
        weeks = set(sorted({row.week for row in recent})[-5:])
        rows = [row for row in recent if row.week in weeks]
        target = upcoming.get(player.club)
        observed = [row for row in rows if row.appeared]
        exposure = [rates(fixtures[row.fixture_id], player.club)
                    if clubs.get((player.player_id, row.fixture_id)) == player.club else None
                    for row in observed]
        forward = rates(target, player.club) if target else None
        value = original.weekly_points[0]
        if (value is not None and forward and forward[0] > 0 and exposure
                and all(exposure) and len({row.week for row in rows}) == len(rows)
                and all(row.events is not None and row.appeared is not None for row in rows)):
            attack_points = mean(row.events.get("goals_scored", 0) * goal_points[player.position]
                                 + 3 * row.events.get("assists", 0) for row in rows)
            sheet_points = mean(row.events.get("clean_sheets", 0) * clean_points[player.position]
                                for row in rows)
            venue, other = ("home", "away") if player.club == target.home else ("away", "home")
            reference = mean(league[venue]), exp(-mean(league[other]))
            neutral_exposure = [reference] * len(exposure)
            coverage["players_with_complete_centering_inputs"] += 1
        else:
            neutral_exposure, exposure = (), ()
        for past_sample, results in ((neutral_exposure, neutral_results), (exposure, centered_results)):
            if not past_sample:
                results.append(original)
                continue
            attack_ratio, clean_ratio = (exposure_ratio(now, list(past))
                                         for now, past in zip(forward, zip(*past_sample)))
            delta = attack_points * (attack_ratio - 1) + sheet_points * (clean_ratio - 1)
            results.append(replace(original, weekly_points=(value + delta,)) if delta else original)
    return tuple(neutral_results), tuple(centered_results), dict(coverage)


def centered(snapshot, baseline, scores, appearances):
    _, forecasts, coverage = common_adjustments(snapshot, baseline, scores, appearances)
    return forecasts, coverage


def decision_matrix(snapshot, bootstrap, vectors):
    squad = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    if squad["current_gameweek"] != snapshot.week:
        return None
    rules = rules_from(json.loads(Path("configs/official-2026-27.json").read_bytes()), bootstrap)
    state, _ = manual_state(squad, rules, snapshot.week)
    continuation = limit_to_club_games(forecast(
        start_week=snapshot.week, deadline=snapshot.deadline,
        players_captured_at=snapshot.players_captured_at, fixtures_captured_at=snapshot.fixtures_captured_at,
        players=snapshot.players, fixtures=snapshot.fixtures, history=snapshot.history,
        covered_weeks=snapshot.covered_weeks, final_week=snapshot.final_week, forecast_weeks=5,
    ), snapshot.fixtures, snapshot.week, 5)
    market = {p.player_id: p for p in snapshot.players}
    policies = {}
    for name, vector in vectors.items():
        move = optimize(vector, state, 1, max_transfers=state.free_transfers, include_captain=True,
                        free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
        xi, = move.weekly_lineups
        captain, vice = select_captains(xi, vector, snapshot)
        own = dict(move.state.purchase_prices)
        points = {item.player.player_id: item.weekly_points[0] for item in vector}
        bench = sorted(own.keys() - set(xi), key=lambda p: (points[p] is None, -(points[p] or 0), p))
        follow = optimize(continuation, move.state, 5, max_transfers=0,
                          free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
        rolling_tail = follow.net_expected_points - sum(
            item.weekly_points[0] for item in continuation if item.player.player_id in follow.weekly_lineups[0]
        )
        scores = {}
        for model, other in vectors.items():
            values = {item.player.player_id: item.weekly_points[0] for item in other}
            immediate = sum(values[p] for p in xi) + values[captain] - move.hit_points
            scores[model] = {"immediate": immediate, "common_four_week_hold_xi_tail": rolling_tail,
                             "combined_projection": immediate + rolling_tail}
        policies[name] = {"in": move.incoming, "out": move.outgoing, "xi": xi, "bench": bench,
                          "captain": captain, "vice": vice, "bank_tenths": move.state.bank_tenths,
                          "next_free_transfers": move.state.free_transfers, "hits": move.hit_points,
                          "legal_single_swaps": affordable_swaps(own, market, move.state.bank_tenths),
                          "cross_scores": scores}
    return {"initial_squad": squad, "policies": policies}


def audit(path, digest, *, controlled=False):
    snapshot, captures = read_input_archive(path, digest)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    baseline, original, scores, *_ = component_forecasts(snapshot, captures)
    appearances = {}
    evidence = context_coverage(snapshot, bootstrap, appearances=appearances)
    neutral, challenger, coverage = common_adjustments(snapshot, baseline, scores, appearances)
    vectors = {"A": baseline, "B": neutral if controlled else original, "C": challenger}
    if controlled:
        vectors["D_fd04107"] = original
    tops, forecast_rows = {}, {}
    for name, vector in vectors.items():
        ranked = sorted((item for item in vector if item.player.buyable and item.weekly_points[0] is not None),
                        key=lambda item: (-item.weekly_points[0], item.player.player_id))
        tops[name] = {"top20": [item.player.player_id for item in ranked[:20]],
                      "projected_7_plus": [item.player.player_id for item in ranked if item.weekly_points[0] >= 7]}
        if controlled:
            tops[name]["all_buyable_ranked"] = [item.player.player_id for item in ranked]
        forecast_rows[name] = {item.player.player_id: item.weekly_points[0] for item in vector}
    return {"week": snapshot.week, "source_sha256": digest,
            "context_archive_sha256": evidence["archive_sha256"], "coverage": coverage,
            "changed_by_position": {name: dict(Counter(item.player.position for base, item in zip(baseline, vector)
                                                       if base.weekly_points != item.weekly_points))
                                    for name, vector in vectors.items()},
            "tops": tops, "forecast_vectors": forecast_rows,
            "top20_overlap": {a+b: len(set(tops[a]["top20"]) & set(tops[b]["top20"]))
                              for a, b in ("AB", "AC", "BC")},
            "decisions": decision_matrix(snapshot, bootstrap, vectors)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controlled", action="store_true")
    args = parser.parse_args()
    print(json.dumps({"classification": "Archived projections only", "origins": [
        audit(path, digest, controlled=args.controlled) for path, digest in ((GW13, SHA13), (GW14, SHA14))
    ]}, sort_keys=True, separators=(",", ":")))
