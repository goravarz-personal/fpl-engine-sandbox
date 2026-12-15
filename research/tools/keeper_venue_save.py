"""Fixed goalkeeper save projection and matched selection replay."""

from collections import defaultdict
from datetime import datetime, timedelta
from itertools import combinations
import json
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.usage_inputs import usage_labels
from pathlib import Path
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked
from research.tools.keeper_opportunity_coverage import run as keeper_rows
from research.tools.official_team_shots import BATCHES, run as shot_receipts
from research.tools.position_event_forecasts import expected_floor
from research.tools.venue_shot_features import accumulate, feature_windows, matchup_rate, shrink


def save_rates(previous, player_id, club, on_target):
    """Separate unsupported fixture adjustments from a known recent sample."""
    own = [row for row in previous if row["keeper"] == player_id and row["club"] == club][-8:]
    if len(own) < 3:
        return None
    base = mean(row["saves"] for row in own)
    league_shots = sum(row["opposing_team_shots_on_target"] for row in previous)
    if on_target is None or league_shots == 0:
        return base, base
    total = sum(row["opposing_team_shots_on_target"] for row in own)
    league_fraction = sum(row["saves"] for row in previous) / league_shots
    adjusted = (sum(row["saves"] for row in own) + 12 * league_fraction) / (total + 12)
    return base, on_target * adjusted


def deadline_history(snapshot, rows):
    """Keep source-dated preceding full starts. Missing provenance is unavailable."""
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    admitted = []
    for row in rows:
        fixture = fixtures.get(row["fixture"])
        if not row.get("available_at") or fixture is None or fixture.kickoff_at is None:
            continue
        timestamp = datetime.fromisoformat(row["available_at"])
        if (fixture.finished is True and fixture.week == row["week"] < snapshot.week
                and row["club"] in (fixture.home, fixture.away)
                and before_deadline(fixture.kickoff_at, timestamp)
                and before_deadline(timestamp, snapshot.deadline)):
            admitted.append(row)
    return sorted(admitted, key=lambda row: (fixtures[row["fixture"]].kickoff_at, row["fixture"], row["keeper"]))


def plan(snapshot, receipts, context, match_rows, *, exploratory=False):
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    vectors, *_ = operational_forecasts(snapshot, receipts, bootstrap, rules_from(profile, bootstrap), 3)
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    target = [f for f in fixtures.values() if f.week == snapshot.week and f.kickoff_at]
    if not target:
        return {}, []
    if exploratory:
        cutoff = min(f.kickoff_at for f in target) - timedelta(days=1)
        prior = {fid for fid, f in fixtures.items() if f.week < snapshot.week and f.kickoff_at
                 and f.kickoff_at < cutoff and f.finished is True}
        groups, league = defaultdict(list), defaultdict(list)
        for fid, row in context.items():
            if fid in prior:
                f = fixtures[fid]
                accumulate(groups, league, f.home, f.away, row["teams"])
        windows = shrink(groups, league)
        history = sorted((row for row in match_rows if row["fixture"] in prior),
                         key=lambda r: (fixtures[r["fixture"]].kickoff_at, r["fixture"]))
    else:
        windows = feature_windows(snapshot, bootstrap, context)
        history = deadline_history(snapshot, match_rows)
    usage = forecast_usage(snapshot, usage_labels(snapshot, receipts))
    estimates = {}
    for row in vectors:
        player = row.player
        points = row.weekly_points[0]
        appearances = [f for f in target if player.club in (f.home, f.away)]
        if player.position != "GK" or points is None or len(appearances) != 1:
            continue
        f, = appearances
        opponent = f.away if f.home == player.club else f.home
        on_target = matchup_rate(windows, f, opponent, "shots_on_target")
        rates = save_rates(history, player.player_id, player.club, on_target)
        minutes = usage.get((player.player_id, f.fixture_id), {}).get("last_five_shrunk", {}).get("expected_minutes")
        adjustment = 0.
        if rates is not None and minutes is not None:
            base, revised = rates
            adjustment = expected_floor(revised * minutes / 90, 3) - expected_floor(base * minutes / 90, 3)
        estimates[player.player_id] = {"fixture": f.fixture_id, "saves": rates,
                                      "recent_five": points, "venue": points + adjustment,
                                      "matchup_supported": on_target is not None}
    pairs = [(a, b) for a, b in combinations(sorted(estimates), 2)
             if estimates[a]["saves"] is not None and estimates[b]["saves"] is not None]
    return estimates, pairs


def evaluate(estimates, pairs, actual, match_rows, week):
    errors = [[], []]
    for row in match_rows:
        pid = row["keeper"]
        if row["week"] != week or pid not in estimates or estimates[pid]["saves"] is None:
            continue
        chosen = estimates[pid]
        if row["fixture"] != chosen["fixture"]:
            continue
        for bucket, estimate in zip(errors, chosen["saves"], strict=True):
            bucket.append((estimate - row["saves"], expected_floor(estimate, 3) - row["saves"] // 3))
    metrics = {}
    for name, rows in zip(("recent_saves", "venue_saves"), errors, strict=True):
        metrics[name] = {"n": len(rows)} | ({
            "save_mae": mean(abs(a) for a, _ in rows), "save_rmse": mean(a*a for a, _ in rows) ** .5,
            "save_points_mae": mean(abs(b) for _, b in rows)} if rows else {})
    deltas, switches = [], 0
    for a, b in pairs:
        if a not in actual or b not in actual:
            continue
        choices = [max((a, b), key=lambda pid: (estimates[pid][arm], -pid))
                   for arm in ("recent_five", "venue")]
        scores = []
        for starter in choices:
            bench = b if starter == a else a
            played = actual[starter] if actual[starter].appeared else actual[bench]
            scores.append(played.points if played.appeared else 0)
        switches += choices[0] != choices[1]
        deltas.append(scores[1] - scores[0])
    return {"save_metrics": metrics, "matched_pairs": len(deltas), "starter_changes": switches,
            "pair_points_delta": sum(deltas), "wins": sum(x > 0 for x in deltas),
            "losses": sum(x < 0 for x in deltas)}


def run():
    rows = keeper_rows()["observations"]
    context = {}
    for batch in BATCHES:
        report = shot_receipts(batch=batch)["fixtures"]
        for fid, record in report.items():
            if int(fid) in context:
                raise ValueError("Duplicate shot fixture")
            context[int(fid)] = record
    result = {}
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, receipts = read_input_archive(path, digest)
        estimates, pairs = plan(snapshot, receipts, context, rows, exploratory=True)
        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        actual = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
        result[snapshot.week] = evaluate(estimates, pairs, actual.players, rows, snapshot.week)
    return {"classification": "Exploratory completed-match order; shots receipt times are later than targets",
            "origins": result}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
