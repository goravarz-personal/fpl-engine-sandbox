"""Replay unconditional form on the complete archived eligible market."""

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import draft_squad
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.commentary_exposure import load_exposure
from research.tools.commentary_goal_conversion import checked_goals, projections as shot_projection
from research.tools.dream_team_benchmark import PROFILE, budget_squad, expected, realized, unrestricted
from research.tools.joint_score_distribution import read_checked
from research.tools.joint_score_ownership import act, score
from research.tools.official_points_benchmark import official_vectors
from research.tools.match_first_goals import GOAL_POINTS, historical_goals, projections as goal_projections
from research.tools.shot_armband_readiness import shot_support, single_future_clubs
from research.tools.position_event_decision_replay import counterfactuals

POLICIES = ("recent_five", "availability_form", "availability_direct", "availability_shots", "official_ep_next")
ARCHIVES = ((GW13, SHA13, ROOT / "gw13-checked-receipts.zip"),
            (GW14, SHA14, ROOT / "gw14-checked-receipts.zip"))


def nomination_usage(registered, prior_weight=0, role_nomination=None):
    """Fit a hurdle with verified dated registration and named-sheet labels only.

    Each row is (nominated, started, minutes). A missing registration or
    incomplete sheet must be excluded by the caller, never supplied as False.
    """
    if any(type(nominated) is not bool or type(start) is not int or start not in (0, 1)
           or type(minutes) is not int or not 0 <= minutes <= 90 or (start and not minutes)
           or (not nominated and (start or minutes)) for nominated, start, minutes in registered):
        raise ValueError("Invalid registered matchday state")
    if not registered:
        return None
    if prior_weight and (prior_weight < 0 or role_nomination is None or not 0 <= role_nomination <= 1):
        raise ValueError("Invalid nomination prior")
    named = [(start, minutes) for nominated, start, minutes in registered if nominated]
    nomination = (len(named) + prior_weight * (role_nomination or 0)) / (len(registered) + prior_weight)
    if not named:
        return {"probability_nomination": nomination, "probability_appearance": None,
                "probability_start": None, "expected_minutes": None}
    return {"probability_nomination": nomination,
            "probability_appearance": nomination * mean(minutes > 0 for _, minutes in named),
            "probability_start": nomination * mean(start for start, _ in named),
            "expected_minutes": nomination * mean(minutes for _, minutes in named)}



def fit_nomination(rows, deadline):
    """Accept complete, registered, strictly earlier fixture observations."""
    trusted, seen = [], set()
    for row in rows:
        if not row["complete_sheet"] or not row["registration_verified"]:
            continue
        if not (before_deadline(row["registered_at"], row["kickoff"])
                and before_deadline(row["kickoff"], row["available_at"])
                and before_deadline(row["available_at"], deadline)):
            continue
        key = row["player"], row["fixture"]
        if key in seen:
            raise ValueError("Duplicate nominal matchday observation")
        seen.add(key)
        trusted.append((row["nominated"], row["started"], row["minutes"]))
    return nomination_usage(trusted)

def unconditional_form(usage, history, baseline):
    appeared = [row.points for row in history if row.minutes > 0]
    if not appeared or usage is None or baseline is None:
        return baseline, "champion_fallback"
    p = 1 - usage["probability_zero"]
    absent = [row.points for row in history if row.minutes == 0]
    # Retain explicitly scored nonappearance events, including cards.
    return p * mean(appeared) + (1 - p) * (mean(absent) if absent else 0), "appearance_weighted_form"


def combine_goals(points, role, estimate, appeared_goals, predicted_goals):
    if estimate is None or not appeared_goals or predicted_goals is None or points is None:
        return points
    old = (1 - estimate["probability_zero"]) * mean(appeared_goals)
    return points + GOAL_POINTS[role] * (predicted_goals - old)


def markets(snapshot, captures, baseline, shot_rows):
    labels = usage_labels(snapshot, captures)
    usage = forecast_usage(snapshot, labels)
    usage_by_player = defaultdict(list)
    for (pid, _), value in usage.items():
        usage_by_player[pid].append(value["last_five_shrunk"])
    recent = defaultdict(list)
    for row in sorted(labels, key=lambda row: (row.week, row.fixture_id)):
        recent[row.player_id].append(row)
    single = single_future_clubs(snapshot)
    players = {p.player_id: p for p in snapshot.players}
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    historical, _ = historical_goals(snapshot, captures, players, labels, fixtures)
    direct_rates, _ = goal_projections(snapshot, captures, baseline)
    shot_matches = shot_support(snapshot, shot_rows)
    eligible_shots = [r for r in shot_rows if r["fixture"] in shot_matches.get(r["player"], ())]
    forecasts, direct, shots, details = [], [], [], {}
    for row in baseline:
        player = row.player
        pid = player.player_id
        estimates = usage_by_player[pid] if player.club in single else []
        estimate = estimates[0] if len(estimates) == 1 else None
        base, *later = row.weekly_points
        used = recent[pid][-5:]
        points, status = unconditional_form(estimate, used, base)
        observed = {s[1]: s[3] for s in historical[pid]}
        played = [r.fixture_id for r in used if r.minutes > 0]
        all_goals = [observed[fid] for fid in played] if all(fid in observed for fid in played) else []
        d_goal = direct_rates.get(pid, {}).get("direct") if all_goals else None
        shot = shot_projection(eligible_shots, pid) if len(shot_matches.get(pid, ())) >= 2 else None
        exposure = [r["minutes"] for r in eligible_shots if r["player"] == pid][-5:]
        shot_goal = (shot["shot_conversion"] * estimate["expected_minutes"] / mean(exposure)
                     if shot and estimate and all_goals else None)
        forecasts.append(replace(row, weekly_points=(points, *later)))
        direct.append(replace(row, weekly_points=(combine_goals(points, player.position, estimate, all_goals, d_goal), *later)))
        shots.append(replace(row, weekly_points=(combine_goals(points, player.position, estimate, all_goals, shot_goal), *later)))
        details[pid] = {"method": status, "usage": estimate, "probability_nomination": None,
                        "direct_goal_fallback": estimate is None or d_goal is None or points is None,
                        "shot_conversion_fallback": shot_goal is None or points is None}
    return tuple(forecasts), tuple(direct), tuple(shots), details


def usage_metrics(details, labels, checked, common):
    starts = {row["id"]: row["stats"].get("starts") for row in json.loads(checked["event"][0])["elements"]
              if len(row["explain"]) == 1 and row["stats"].get("starts") in (0, 1)}
    pairs = [(details[p]["usage"], labels.minutes[p], starts[p]) for p in common
             if details[p]["usage"] and p in starts]
    return {"n": len(pairs), "nomination_n": 0,
            "start_brier": mean((usage["probability_start"] - start) ** 2 for usage, _, start in pairs),
            "appearance_brier": mean(((1 - usage["probability_zero"]) - (minutes > 0)) ** 2
                                    for usage, minutes, _ in pairs),
            "minutes_mae": mean(abs(usage["expected_minutes"] - minutes) for usage, minutes, _ in pairs)}


def run(sources=ARCHIVES, *, decision_diagnostics=False):
    if not sources:
        raise ValueError("Provide at least one retained archived origin and checked outcome")
    profile = json.loads(PROFILE.read_bytes())
    origins, states, previous = {}, {}, None
    weeks = range(3, 15)
    exposures, _, _, exposure_evidence = load_exposure(weeks)
    goal_truth = checked_goals(weeks)
    shot_rows = [r | {"goals": goal_truth[key][0]} for r in exposures
                 if (key := (r["week"], r["fixture"], r["player"])) in goal_truth
                 and goal_truth[key][0] <= r["on_target"]]
    for path, digest, checked_path in sources:
        snapshot, captures = read_input_archive(path, digest)
        if snapshot.season != profile["season"]:
            raise ValueError("Archived market requires the matching verified season rules")
        if previous and (snapshot.season != previous.season or snapshot.week != previous.week + 1
                         or not before_deadline(previous.deadline, snapshot.players_captured_at)
                         or not before_deadline(previous.deadline, snapshot.fixtures_captured_at)):
            raise ValueError("Carried paths require consecutively refreshed markets")
        previous = snapshot
        raw = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, raw)
        baseline, unavailable, *_ = operational_forecasts(snapshot, captures, raw, rules, 3)
        form, direct, shots, details = markets(snapshot, captures, baseline, shot_rows)
        official, _ = official_vectors(snapshot, captures["raw_bootstrap"], baseline)
        # The archived official field covers every operationally scored player.
        if any(a.weekly_points[0] is not None and b.weekly_points[0] is None for a, b in zip(baseline, official)):
            raise ValueError("Official reference lacks matched active market coverage")
        if not states:
            states = dict.fromkeys(POLICIES, draft_squad(baseline, 1000))
        vectors = dict(zip(POLICIES, (baseline, form, direct, shots, official), strict=True))
        plans, starts = {}, states.copy()
        for name, rows in vectors.items():
            states[name], move = act(snapshot, rows, states[name], rules)
            plans[name] = {"carried": move, "dream_xi": unrestricted(rows),
                           "dream_squad": budget_squad(rows, snapshot)}
        checked = read_checked(checked_path)
        labels = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
        market = {p.player_id for p in snapshot.players if p.buyable}
        common = sorted(market & labels.players.keys())
        for name, rows in vectors.items():
            predictions = expected(rows)
            scoring = {p: (0.0 if p in unavailable else predictions[p]) for p in common}
            errors = [abs(scoring[p] - labels.players[p].points) for p in common if scoring[p] is not None]
            missed = [abs(scoring[p] - labels.players[p].points) for p in common
                      if scoring[p] is not None and not labels.players[p].appeared]
            ranking = sorted((p for p in common if predictions[p] is not None), key=lambda p: (-predictions[p], p))
            plans[name].update(
                market_scored=len(errors), market_mae=mean(errors) if errors else None,
                nonappearance_mae=mean(missed) if missed else None,
                top20_seven_plus=sum(labels.players[p].points >= 7 for p in ranking[:20]),
                top20_ten_plus=sum(labels.players[p].points >= 10 for p in ranking[:20]),
                top20_fifteen_plus=sum(labels.players[p].points >= 15 for p in ranking[:20]),
                carried_settled=score(plans[name]["carried"], labels),
                dream_xi_settled=realized(plans[name]["dream_xi"], labels.players),
                dream_squad_settled=realized(plans[name]["dream_squad"], labels.players),
            )
        attribution = counterfactuals(snapshot, vectors, starts, plans, rules, labels)
        origins[snapshot.week] = {"deadline_sha256": digest, "checked_sha256": checked["event"][1].digest,
                                  "buyable": len(market), "checked_buyable": len(common),
                                  "checked_nonappearances": sum(not labels.players[p].appeared for p in common),
                                  "form_methods": dict(Counter(details[p]["method"] for p in market)),
                                  "direct_support": sum(not details[p]["direct_goal_fallback"] for p in market),
                                  "shot_support": sum(not details[p]["shot_conversion_fallback"] for p in market),
                                  "masked_confirmed_unavailable": len(market & unavailable),
                                  "usage_calibration": usage_metrics(details, labels, checked, common),
                                  "hold_from_champion_state": attribution["baseline_hold_realized"],
                                  "same_state_attribution": attribution["effects"], "policies": plans}
        if decision_diagnostics:
            from research.tools.decision_quality import analyze

            origins[snapshot.week]["decision_quality"] = analyze(snapshot, vectors, plans, labels)
    return {"classification": "Observed archived market replay; operational champion unchanged",
            "support": "Unknown nomination uses the direct market usage estimator; unsupported event terms retain availability form",
            "exposure_evidence": exposure_evidence,
            "origins": origins}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", nargs=3, action="append", metavar=("ARCHIVE", "SHA256", "CHECKED"))
    parser.add_argument("--decision-diagnostics", action="store_true")
    args = parser.parse_args()
    sources = [(Path(path), digest, Path(checked)) for path, digest, checked in args.origin] if args.origin else ARCHIVES
    print(json.dumps(run(sources, decision_diagnostics=args.decision_diagnostics), sort_keys=True, separators=(",", ":")))
