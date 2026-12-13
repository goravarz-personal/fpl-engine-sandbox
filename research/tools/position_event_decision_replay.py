"""Compare position components and isolated venue effects on checked archived markets."""

from collections import Counter
from dataclasses import replace
import json
from math import isfinite

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import SquadState, draft_squad
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.dream_team_benchmark import PROFILE, budget_squad, expected, realized, unrestricted
from research.tools.high_return_metrics import rank_metrics
from research.tools.joint_score_distribution import read_checked
from research.tools.joint_score_ownership import act, score
from research.tools.position_event_forecasts import run_origin

ARMS = ("recent_five", "position_event", "keeper_opponent", "outfield_opponent", "venue_event")


def current_component(row, week, position, variant):
    if position == "GK":
        return row[variant] if "conceded_rate" in row else None
    target = [fixture.get("total_points") for fixture in row.get("outfield_fixtures", ())
              if fixture["week"] == week]
    # Existing usage model assumes a single upcoming club fixture.
    return target[0] if len(target) == 1 else None


def replace_common(baseline, week, neutral, adjusted):
    first, second, support = [], [], Counter()
    for original in baseline:
        pid, role = original.player.player_id, original.player.position
        a, b = neutral[pid], adjusted[pid]
        left = current_component(a, week, role, "keeper_player_rate")
        right = current_component(b, week, role, "keeper_fixture")
        floor = a["recent_five"]
        if all(x is not None and isfinite(x) for x in (left, right, floor, original.weekly_points[0])):
            support[role] += 1
            base, *later = original.weekly_points
            first.append(replace(original, weekly_points=(base + left - floor, *later)))
            second.append(replace(original, weekly_points=(base + right - floor, *later)))
        else:
            first.append(original)
            second.append(original)
    prior = tuple(first)
    venue = tuple(second)
    keeper_only = tuple(b if a.player.position == "GK" else a for a, b in zip(prior, venue, strict=True))
    outfield_only = tuple(a if a.player.position == "GK" else b for a, b in zip(prior, venue, strict=True))
    return dict(zip(ARMS, (baseline, prior, keeper_only, outfield_only, venue), strict=True)), dict(support)



def attributed_net(cell, reference):
    if "points" not in cell or "points" not in reference:
        return None
    return cell["points"] - reference["points"]


def counterfactuals(snapshot, vectors, starts, plans, rules, labels):
    """Cross-evaluate already selected transfer and armband choices using checked outcomes."""
    reference = plans["recent_five"]["carried"]
    benchmark_state = starts["recent_five"]
    _, hold = act(snapshot, vectors["recent_five"], benchmark_state, rules, allow_transfers=False)
    hold_score = score(hold, labels)
    reference_score = score(reference, labels)
    effects = {}
    for name in vectors:
        chosen = plans[name]["carried"]
        chosen_score = score(chosen, labels)
        if starts[name] != benchmark_state:
            effects[name] = {"status": "diverged_prior_ownership"}
            continue
        frozen_post = SquadState(**chosen["after"])
        _, own_roster_reference_lineup = act(
            snapshot, vectors["recent_five"], frozen_post, rules, allow_transfers=False
        )
        c, v = select_captains(chosen["xi"], vectors["recent_five"], snapshot)
        roster_reference = score(own_roster_reference_lineup | {"hit_points": chosen["hit_points"]}, labels)
        lineup_reference = score(chosen | {"captain": c, "vice": v}, labels)
        effects[name] = {
            "ordered_roster_effect": attributed_net(roster_reference, reference_score),
            "ordered_lineup_bench_effect": attributed_net(lineup_reference, roster_reference),
            "ordered_armband_effect": attributed_net(chosen_score, lineup_reference),
            "net_delta_vs_common_hold": attributed_net(chosen_score, hold_score),
        }
    return {"baseline_hold": hold, "baseline_hold_realized": hold_score, "effects": effects}


def run():
    profile = json.loads(PROFILE.read_bytes())
    origins, states, previous = {}, {}, None
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        if previous and (snapshot.week != previous.week + 1 or snapshot.season != previous.season
                         or not before_deadline(previous.deadline, snapshot.players_captured_at)
                         or not before_deadline(previous.deadline, snapshot.fixtures_captured_at)):
            raise ValueError("Carried decision paths require successive deadline releases")
        previous = snapshot
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        baseline, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        neutral = run_origin(path, digest, score_outfield=True, adjust_attacking_exposure=False)
        venue = run_origin(path, digest, score_outfield=True)
        vectors, support = replace_common(baseline, snapshot.week, neutral["vectors"], venue["vectors"])
        if not states:
            states = dict.fromkeys(ARMS, draft_squad(baseline, 1000))
        plans, starts = {}, states.copy()
        for name, rows in vectors.items():
            states[name], action = act(snapshot, rows, states[name], rules)
            plans[name] = {"carried": action, "dream_xi": unrestricted(rows), "dream_squad": budget_squad(rows, snapshot)}

        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        labels = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
        truth = {pid: row.points for pid, row in labels.players.items()}
        values = {name: expected(rows) for name, rows in vectors.items()}
        common = {pid for pid in truth if all(v.get(pid) is not None for v in values.values())}
        for name, plan in plans.items():
            plan["carried_net"] = score(plan["carried"], labels)
            plan["dream_xi_checked"] = realized(plan["dream_xi"], labels.players)
            plan["dream_squad_checked"] = realized(plan["dream_squad"], labels.players)
            ranked = sorted(common, key=lambda pid: (-values[name][pid], pid))
            plan["top20_hits"] = {t: sum(truth[p] >= t for p in ranked[:20]) for t in (7, 10, 15)}
        origins[snapshot.week] = {
            "archive_sha256": digest, "results_sha256": checked["event"][1].digest,
            "component_support": support, "common_checked": len(common), "policies": plans,
            "common_start_attribution": counterfactuals(snapshot, vectors, starts, plans, rules, labels),
            "by_position": rank_metrics(values, truth,
                                        {p: r.position for p, r in labels.players.items()}, labels.minutes),
        }
    for origin in origins.values():
        policies = origin["policies"]
        base, keeper, outfield, both = (policies[name]["carried_net"].get("points") for name in ARMS[1:])
        origin["factorial_carried_net"] = (
            {"keeper": keeper - base, "outfield": outfield - base, "interaction": both - keeper - outfield + base}
            if all(value is not None for value in (base, keeper, outfield, both)) else None
        )
    return {"classification": "Exploratory replay of observed public archives on hypothetical ownership",
            "venue_change": "Opponent adjustment for keeper concessions and outfield attacking exposure",
            "unchanged_between_events": "Outfield clean sheet and appearance components",
            "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
