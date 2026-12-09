"""Research-only, prior-receipt goal and goalkeeper forecasts."""

from collections import defaultdict
from dataclasses import asdict
from dataclasses import replace
import json
from pathlib import Path
from math import exp
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.availability import operational_availability
from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import before_deadline, forecast
from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.minutes import minutes_forecast
from fpl_engine.opponent_components import checked_scores
from fpl_engine.recommend import rules_from
from fpl_engine.transfers import optimize
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.opponent_components import context_coverage
from research.tools.underlying_event_coverage import explicit_number

GOAL_POINTS = {"GK": 10, "DEF": 6, "MID": 5, "FWD": 4}
PRIOR_MINUTES = 450


SCORE_COMPONENTS = {
    "appearance_points": "minutes",
    "goal_points": "goals_scored",
    "fpl_assist_points": "assists",
    "clean_sheet_points": "clean_sheets",
    "goals_conceded_deduction": "goals_conceded",
    "defensive_contribution_points": "defensive_contribution",
}


def expected_floor(rate, multiple):
    """Expected scoring increments under a Poisson count."""
    mass = exp(-rate)
    total = 0.0
    for count in range(1, 100):
        mass *= rate / count
        total += (count // multiple) * mass
    return total


def goalkeeper_components(minutes, probability_sixty, conceded_rate, save_rate):
    # Approximate a qualifying clean sheet over a full match.
    expected_clean = probability_sixty * exp(-conceded_rate)
    return (4 * expected_clean + expected_floor(save_rate * minutes / 90, 3)
            - expected_floor(conceded_rate * minutes / 90, 2)), expected_clean


def scheduled_keeper_components(snapshot, club, minutes, probability_sixty,
                                save_rate, allowed, scored, league):
    """Return distinct component estimates for the next five known club fixtures."""
    fixtures = sorted((f for f in snapshot.fixtures if f.week >= snapshot.week
                       and club in (f.home, f.away)),
                      key=lambda f: (f.week, f.kickoff_at or snapshot.deadline, f.fixture_id))
    projections = []
    for fixture in fixtures[:5]:
        venue, other = ("H", "A") if fixture.home == club else ("A", "H")
        opponent = fixture.away if venue == "H" else fixture.home
        club_sample, opponent_sample = allowed.get((club, venue)), scored.get((opponent, other))
        result = {"fixture_id": fixture.fixture_id, "week": fixture.week, "venue": venue,
                  "opponent": opponent, "kickoff": fixture.kickoff_at.isoformat() if fixture.kickoff_at else None}
        if fixture.kickoff_at is None or not before_deadline(snapshot.deadline, fixture.kickoff_at):
            projections.append(result)
            continue
        if club_sample and opponent_sample and league.get(other):
            prior = mean(league[other])
            home_rate = (sum(club_sample) + 5 * prior) / (len(club_sample) + 5)
            opponent_rate = (sum(opponent_sample) + 5 * prior) / (len(opponent_sample) + 5)
            conceded = (home_rate + opponent_rate) / 2
            total, clean = goalkeeper_components(minutes, probability_sixty, conceded, save_rate)
            expected_saves = save_rate * minutes / 90
            result.update(expected_minutes=minutes, clean_sheet_points=4 * clean,
                          save_points=expected_floor(expected_saves, 3), expected_saves=expected_saves,
                          goals_conceded_deduction=-expected_floor(conceded * minutes / 90, 2),
                          component_points=total)
        projections.append(result)
    return projections


def outfield_fixtures(snapshot, player, records, population, usage, allowed, scored, league,
                      *, scored_residual=None, adjust_attacking_exposure=True):
    """Forecast additive supported components only for each scheduled fixture."""
    minutes = usage["expected_minutes"]
    keeper_rows = scheduled_keeper_components(snapshot, player.club, minutes,
                                              usage["probability_sixty"], 0, allowed, scored, league)
    xg_prior = sum(row[3] for row in population) / sum(row[1] for row in population)
    goal_rate = (sum((row[2] + row[3]) / 2 for row in records) + PRIOR_MINUTES*xg_prior) / (
        sum(row[1] for row in records) + PRIOR_MINUTES)
    assist_rate = None
    role_xa = [row for row in population if row[6] is not None]
    if role_xa and all(row[6] is not None for row in records):
        prior = sum(float(row[6]) for row in role_xa) / sum(row[1] for row in role_xa)
        assist_rate = (sum(float(row[6]) for row in records) + PRIOR_MINUTES * prior) / (
            sum(row[1] for row in records) + PRIOR_MINUTES)
    defensive = [row for row in population if row[7] is not None]
    defensive_points = None
    if defensive and all(row[7] is not None for row in records):
        prior = mean(row[7] for row in defensive)
        defensive_points = (1-usage["probability_zero"]) * (
            sum(row[7] for row in records) + 5 * prior) / (len(records)+5)
    fpl_assist_rate = None
    if scored_residual is not None:
        role_assists = [row for row in population if row[9] is not None]
        if role_assists and all(row[9] is not None for row in records):
            prior = sum(row[9] for row in role_assists) / sum(row[1] for row in role_assists)
            fpl_assist_rate = (sum(row[9] for row in records) + PRIOR_MINUTES * prior) / (
                sum(row[1] for row in records) + PRIOR_MINUTES)

    from research.tools.opponent_exposure import exposure_ratio

    def expected_concessions(opponent, venue):
        other = "A" if venue == "H" else "H"
        avg = mean(league[venue])
        observed = allowed.get((opponent, other))
        return (sum(observed) + 5 * avg) / (len(observed) + 5) if observed else None

    fixture_map = {fixture.fixture_id: fixture for fixture in snapshot.fixtures}
    prior_exposure = []
    for record in records:
        f = fixture_map[record[8]]
        was_home = f.home == player.club
        prior_exposure.append(expected_concessions(f.away if was_home else f.home, "H" if was_home else "A"))
    result = []
    for row in keeper_rows:
        item = {key: row[key] for key in ("week", "fixture_id", "kickoff", "opponent", "venue")}
        if "component_points" in row:
            # Center on the verified exposure already incorporated in the
            # observed player rates. Treat missing support as neutral.
            upcoming = expected_concessions(row["opponent"], row["venue"])
            ratio = (exposure_ratio(upcoming, prior_exposure)
                     if adjust_attacking_exposure and upcoming and all(prior_exposure) else 1.0)
            item.update(expected_minutes=minutes,
                        goal_points=GOAL_POINTS[player.position]*goal_rate*minutes*ratio,
                        assist_points_proxy=None if assist_rate is None else 3*assist_rate*minutes*ratio,
                        clean_sheet_points=row["clean_sheet_points"] * {"DEF":1, "MID":.25, "FWD":0}[player.position],
                        defensive_contribution_points=defensive_points)
            if scored_residual is not None:
                item.update(probability_start=usage["probability_start"],
                            appearance_points=1 - usage["probability_zero"] + usage["probability_sixty"],
                            fpl_assist_points=None if fpl_assist_rate is None else 3 * minutes * fpl_assist_rate * ratio,
                            goals_conceded_deduction=row["goals_conceded_deduction"] if player.position == "DEF" else 0,
                            unmodeled_points_residual=scored_residual)
                components = ("goal_points", "clean_sheet_points", "defensive_contribution_points",
                              "appearance_points", "fpl_assist_points", "goals_conceded_deduction",
                              "unmodeled_points_residual")
                item["total_points"] = sum(item[k] for k in components) if all(
                    item[k] is not None for k in components) else None
        result.append(item)
    return result


def run_origin(path, digest, *, keeper_preview=False, outfield_preview=False, score_outfield=False, diagnose_scale=False, diagnose_coverage=False, adjust_attacking_exposure=True):
    snapshot, receipts = read_input_archive(path, digest)
    labels = usage_labels(snapshot, receipts)
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    verified = {}
    context = context_coverage(snapshot, bootstrap, appearances=verified)
    players = {p.player_id: p for p in snapshot.players}
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    targets = {club: f for f in snapshot.fixtures if f.week == snapshot.week for club in (f.home, f.away)}
    raw = {}
    for name, (body, _) in receipts.items():
        if name.startswith("raw_event_"):
            for element in json.loads(body)["elements"]:
                if len(element["explain"]) == 1:
                    explanation, = element["explain"]
                    raw[element["id"], explanation["fixture"]] = element["stats"], explanation["stats"]

    inputs_by_player = defaultdict(list)
    pooled = defaultdict(list)
    rejected = {}
    for row in labels:
        key = row.player_id, row.fixture_id
        player = players[row.player_id]
        if not row.minutes:
            continue
        sources = verified.get(key, ())
        if len(sources) != 1 or sources[0][0] != player.club:
            rejected[key] = "historical_fixture_identity"
            continue
        if key not in raw:
            rejected[key] = "missing_event_explanation"
            continue
        stats, components = raw[key]
        fields = [explicit_number(stats.get(field)) for field in ("goals_scored", "expected_goals", "saves")]
        if any(field is None for field in fields):
            rejected[key] = "missing_event_stats"
            continue
        goals, xg, saves = map(float, fields)
        keeper_points = sum(s["points"] for s in components
                            if s["identifier"] in {"clean_sheets", "saves", "goals_conceded"})
        xa = explicit_number(stats.get("expected_assists"))
        defending = explicit_number(stats.get("defensive_contribution"))
        defensive_points = (sum(s["points"] for s in components if s["identifier"] == "defensive_contribution")
                            if defending is not None else None)
        assists = explicit_number(stats.get("assists"))
        modeled = sum(s["points"] for s in components if s["identifier"] in {
            "minutes", "goals_scored", "assists", "clean_sheets", "defensive_contribution", "goals_conceded"
        })
        values = (row.week, row.minutes, goals, xg, saves, keeper_points, xa, defensive_points,
                  row.fixture_id, None if assists is None else float(assists), modeled)
        inputs_by_player[row.player_id].append(values)
        pooled[player.position].append(values)

    baseline = forecast(
        start_week=snapshot.week, deadline=snapshot.deadline,
        players_captured_at=snapshot.players_captured_at, fixtures_captured_at=snapshot.fixtures_captured_at,
        players=snapshot.players, fixtures=snapshot.fixtures, covered_weeks=snapshot.covered_weeks,
        history=snapshot.history, forecast_weeks=1, gameweek_form="recent_five",
    )
    appearance = forecast_usage(snapshot, labels)
    scored, allowed, league = defaultdict(list), defaultdict(list), defaultdict(list)
    scores = checked_scores(snapshot, receipts)
    for fixture_id, (home, away) in scores.items():
        fixture = fixtures[fixture_id]
        for club, venue, goals, against in ((fixture.home, "H", home, away),
                                             (fixture.away, "A", away, home)):
            scored[club, venue].append(goals)
            allowed[club, venue].append(against)
            league[venue].append(goals)

    history = defaultdict(list)
    for row in labels:
        history[row.player_id].append(row)
    vectors, coverage = {}, {}
    for row in baseline:
        player = row.player
        pid, position = player.player_id, player.position
        base, = row.weekly_points
        result = {"recent_five": base, "goals_only": base, "xg_recent_three": base,
                  "xg_recent_five": base, "keeper_player_rate": base, "keeper_fixture": base}
        vectors[pid] = result
        fixture = targets.get(player.club)
        if fixture is None:
            coverage[pid] = ["missing_target_fixture"]
            continue
        if base is None or (pid, fixture.fixture_id) not in appearance:
            coverage[pid] = ["missing_usage_or_form"]
            continue
        records = sorted(inputs_by_player[pid])
        available = history[pid]
        weeks = set(sorted({r.week for r in available})[-5:])
        recent = [r for r in available if r.week in weeks]
        if (not weeks or len(recent) != len(weeks)
                or not records or {r[0] for r in records} != {r.week for r in recent if r.minutes}):
            coverage[pid] = sorted({rejected[r.player_id, r.fixture_id] for r in recent
                                    if (r.player_id, r.fixture_id) in rejected}) or ["insufficient_usage_history"]
            continue
        coverage[pid] = []
        usage = appearance[pid, fixture.fixture_id]["last_five_shrunk"]
        minutes = usage["expected_minutes"]
        population = pooled[position]
        total_minutes = sum(x[1] for x in population)
        position_goals = sum(x[2] for x in population) / total_minutes
        base_goals = sum(x[2] for x in records) / len(weeks)
        for name, selected, use_xg in (
            ("goals_only", records[-5:], False),
            ("xg_recent_three", records[-3:], True),
            ("xg_recent_five", records[-5:], True),
        ):
            goal_mass = sum((r[2] + r[3]) / 2 if use_xg else r[2] for r in selected)
            rate = (goal_mass + PRIOR_MINUTES * position_goals) / (
                sum(r[1] for r in selected) + PRIOR_MINUTES)
            result[name] = base + GOAL_POINTS[position] * (rate * minutes - base_goals)
        result.update(expected_minutes=minutes, probability_start=usage["probability_start"],
                      probability_sixty=usage["probability_sixty"])

        if position != "GK":
            if outfield_preview or score_outfield:
                residual = base - sum(record[10] for record in records) / len(weeks) if score_outfield else None
                if diagnose_scale and residual is not None:
                    explained = defaultdict(float)
                    for record in records:
                        _, component_rows = raw[pid, record[8]]
                        for component in component_rows:
                            explained[component["identifier"]] += component["points"]
                    result["observed_form_components"] = {
                        name: explained[key] / len(weeks) for name, key in SCORE_COMPONENTS.items()
                    } | {"unmodeled_points_residual": residual}
                    result["observed_form_usage"] = {
                        "minutes": mean(r.minutes for r in recent),
                        "positive_minutes": mean(r.minutes > 0 for r in recent),
                        "sixty_minutes": mean(r.minutes >= 60 for r in recent),
                        "start": mean(r.starts for r in recent),
                    }
                    result["projected_usage"] = usage
                    result["prior_attacking_totals"] = {
                        "minutes": sum(r[1] for r in records), "goals": sum(r[2] for r in records),
                        "xg": sum(r[3] for r in records),
                        "xa": sum(float(r[6]) for r in records) if all(r[6] is not None for r in records) else None,
                        "fpl_assists": sum(r[9] for r in records) if all(r[9] is not None for r in records) else None,
                    }
                    historical_usage = asdict(minutes_forecast((r.starts, r.minutes) for r in recent))
                    result["observed_usage_counterfactual"] = outfield_fixtures(
                        snapshot, player, records, population, historical_usage, allowed, scored, league,
                        scored_residual=residual,
                    )
                result["outfield_fixtures"] = outfield_fixtures(
                    snapshot, player, records, population, usage, allowed, scored, league,
                    scored_residual=residual, adjust_attacking_exposure=adjust_attacking_exposure,
                )
            continue
        venue, other = ("H", "A") if fixture.home == player.club else ("A", "H")
        opponent = fixture.away if venue == "H" else fixture.home
        club_rates, opponent_rates = allowed[player.club, venue], scored[opponent, other]
        role_saves = sum(r[4] for r in population) / total_minutes
        save_rate = 90 * (sum(r[4] for r in records) + PRIOR_MINUTES * role_saves) / (
            sum(r[1] for r in records) + PRIOR_MINUTES)
        old_component = sum(r[5] for r in records) / len(weeks)
        if keeper_preview:
            result["next_fixtures"] = scheduled_keeper_components(
                snapshot, player.club, minutes, usage["probability_sixty"], save_rate, allowed, scored, league
            )
            for item in result["next_fixtures"]:
                if "component_points" in item:
                    item["points_with_unchanged_residual"] = base - old_component + item["component_points"]

        if not club_rates or not opponent_rates:
            coverage[pid] = ["missing_venue_score_evidence"]
            continue
        prior = mean(league[other])

        def shrink(rates):
            return (sum(rates) + 5 * prior) / (len(rates) + 5)

        conceded = (shrink(club_rates) + shrink(opponent_rates)) / 2
        simple, _ = goalkeeper_components(minutes, usage["probability_sixty"],
                                          shrink(club_rates), save_rate)
        conditioned, p_clean = goalkeeper_components(minutes, usage["probability_sixty"],
                                                      conceded, save_rate)
        result.update(keeper_player_rate=base + simple - old_component,
                      keeper_fixture=base + conditioned - old_component,
                      clean_sheet_eligible_proxy=p_clean, saves_mean_proxy=save_rate * minutes / 90,
                      conceded_rate=conceded)

    settled = {event["id"]: (event["finished"], event["data_checked"]) for event in bootstrap["events"]}
    return {"week": snapshot.week, "sources": {"input_sha256": digest,
                                              "context": context["archive_sha256"]},
            "eligible_linked_appearances": sum(map(len, inputs_by_player.values())),
            "goal_players": sum("expected_minutes" in row for row in vectors.values()),
            "keeper_players": sum("conceded_rate" in row for row in vectors.values()),
            "target_official_flags_at_capture": settled[snapshot.week],
            "projected_decisions": decision_diagnostic(snapshot, receipts, bootstrap, baseline, vectors),
            "vectors": vectors, **({"coverage_reasons": coverage} if diagnose_coverage else {})}


def decision_diagnostic(snapshot, receipts, bootstrap, baseline, vectors):
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    if settings["current_gameweek"] != snapshot.week:
        return None
    rules = rules_from(json.loads(Path("configs/official-2026-27.json").read_bytes()), bootstrap)
    state, _ = manual_state(settings, rules, snapshot.week)
    policies = ("recent_five", "goals_only", "xg_recent_three", "xg_recent_five",
                "keeper_player_rate", "keeper_fixture")
    choices, models = {}, {}
    for policy in policies:
        entries = tuple(replace(row, weekly_points=(vectors[row.player.player_id][policy],))
                        for row in baseline)
        masked, _, _ = operational_availability(entries, snapshot, bootstrap,
                                                receipts["raw_bootstrap"][1].available_at, 3)
        move = optimize(masked, state, 1, max_transfers=state.free_transfers,
                        hit_cost=rules.hit_cost, free_transfer_cap=rules.free_transfer_cap,
                        include_captain=True)
        xi, = move.weekly_lineups
        captain, vice = select_captains(xi, masked, snapshot)
        choices[policy] = {"in": move.incoming, "out": move.outgoing, "xi": xi,
                           "captain": captain, "vice": vice, "bank_tenths": move.state.bank_tenths,
                           "free_transfers": move.state.free_transfers, "hits": move.hit_points}
        models[policy] = {r.player.player_id: r.weekly_points[0] for r in masked}
    for decision in choices.values():
        decision["cross_scores"] = {
            policy: sum(points[p] for p in decision["xi"]) + points[decision["captain"]] - decision["hits"]
            for policy, points in models.items()
        }
    return choices


if __name__ == "__main__":
    print(json.dumps({"classification": "Predeadline input diagnostics only; held-out evaluation pending",
                      "origins": [run_origin(GW13, SHA13), run_origin(GW14, SHA14)]},
                     sort_keys=True, separators=(",", ":")))
