"""Predeadline usage forecasts and an outcome-gated chronological audit."""
from collections import defaultdict
from dataclasses import asdict
from math import log
from statistics import mean

from fpl_engine.forecast import before_deadline
from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.usage_inputs import official_usage_labels


def forecast_usage(snapshot, labels):
    """Forecast fixture minutes independently of the operational points model."""
    people = {p.player_id: p for p in snapshot.players}
    recent, pooled = defaultdict(list), defaultdict(list)
    seen = set()
    for row in sorted(labels, key=lambda r: (r.week, r.fixture_id, r.player_id)):
        key = row.player_id, row.fixture_id
        if (row.week >= snapshot.week or not before_deadline(row.available_at, snapshot.deadline)
                or row.player_id not in people or key in seen):
            raise ValueError("Usage fit requires unique, checked prior labels")
        seen.add(key)
        observation = row.starts, row.minutes
        recent[row.player_id].append(observation)
        pooled[people[row.player_id].position].append(observation)
    priors = {role: counts(values) for role, values in pooled.items()}
    forecasts = {}
    targets = defaultdict(list)
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            targets[fixture.home].append(fixture.fixture_id)
            targets[fixture.away].append(fixture.fixture_id)
    for player in people.values():
        if player.position not in priors:
            continue
        baseline = minutes_forecast((), prior=priors[player.position], prior_weight=1)
        challenger = minutes_forecast(recent[player.player_id][-5:], prior=priors[player.position],
                                      prior_weight=3)
        for fixture in targets[player.club]:
            forecasts[player.player_id, fixture] = {
                "position_only": asdict(baseline), "last_five_shrunk": asdict(challenger)}
    return forecasts


def score_usage(joined, policies=("position_only", "last_five_shrunk")):
    """Compute symmetric metrics on identical player-fixture observations."""
    if not joined:
        return {"observations": 0, "status": "no_eligible_outcomes"}
    result = {}
    for policy in policies:
        rows = [(forecast[policy], actual) for forecast, actual in joined]
        metrics = {"minutes_mae": mean(abs(r["expected_minutes"] - a.minutes) for r, a in rows),
                   "minutes_rmse": mean((r["expected_minutes"] - a.minutes)**2 for r, a in rows)**.5}
        for label, get in (("start", lambda r, a: (r["probability_start"], bool(a.starts))),
                           ("positive_minutes", lambda r, a: (1-r["probability_zero"], a.minutes > 0)),
                           ("zero_minutes", lambda r, a: (r["probability_zero"], a.minutes == 0))):
            values = [get(r, a) for r, a in rows]
            bins = defaultdict(list)
            for p, y in values:
                bins[min(int(p*5), 4)].append((p, y))
            metrics[label] = {
                "brier": mean((p-y)**2 for p, y in values),
                "log_loss": mean(-log(max(1e-15, p if y else 1-p)) for p, y in values),
                "calibration": [{"band": band, "n": len(items),
                                 "mean_forecast": mean(p for p, _ in items),
                                 "observed_rate": mean(y for _, y in items)}
                                for band, items in sorted(bins.items())],
            }
        for branch, key, predicate in (
            ("starter", "start_minutes", lambda row: row.starts),
            ("substitute", "substitute_minutes", lambda row: not row.starts and row.minutes > 0),
        ):
            selected = [abs(r[key]-a.minutes) for r, a in rows if predicate(a) and r[key] is not None]
            metrics[branch] = {"n": len(selected), "minutes_mae": mean(selected) if selected else None}
        result[policy] = metrics
    return {"status": "observed", "observations": len(joined), "metrics": result}


def chronological_audit(earlier, older_digest, later, newer_digest, *,
                        predictor=forecast_usage, policies=("position_only", "last_five_shrunk"),
                        by_position=False):
    origin, training = official_usage_labels(earlier, older_digest)
    settlement, actual = official_usage_labels(later, newer_digest)
    if (origin.season != settlement.season or settlement.week <= origin.week
            or not before_deadline(origin.deadline, settlement.deadline)):
        raise ValueError("Usage evaluation requires a later official archive from the same season")
    estimates = predictor(origin, training)
    target = [row for row in actual if row.week == origin.week
              and not before_deadline(row.available_at, origin.deadline)]
    old_fixtures = {f.fixture_id: (f.home, f.away, f.week, f.kickoff_at) for f in origin.fixtures}
    new_fixtures = {f.fixture_id: (f.home, f.away, f.week, f.kickoff_at) for f in settlement.fixtures}
    original_clubs = {p.player_id: p.club for p in origin.players}
    updated_clubs = {p.player_id: p.club for p in settlement.players}
    matches = []
    for row in target:
        key = row.player_id, row.fixture_id
        if (key in estimates and old_fixtures[row.fixture_id] == new_fixtures[row.fixture_id]
                and original_clubs[row.player_id] == updated_clubs.get(row.player_id)):
            matches.append((estimates[key], row))
    breakdown = {}
    if by_position:
        positions = {p.player_id: p.position for p in origin.players}
        breakdown["by_position"] = {
            role: score_usage([(prediction, row) for prediction, row in matches
                               if positions[row.player_id] == role], policies)
            for role in sorted(set(positions.values()))
        }
    return {"origin_week": origin.week, "later_receipt_week": settlement.week,
            "training_fixture_labels": len(training), "forecast_fixture_rows": len(estimates),
            "later_checked_target_labels": len(target), **score_usage(matches, policies), **breakdown}
