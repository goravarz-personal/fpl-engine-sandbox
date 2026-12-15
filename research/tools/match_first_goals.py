"""Fixed match-first goal allocation on archived official deadline captures.

The team stage pools checked scorelines by venue. The player stage allocates
the resulting goal budget using duration-weighted historical scoring rates.
Only the goal component of Recent Five is replaced for decision comparison.
"""

from collections import Counter, defaultdict
from dataclasses import replace
import json
from math import exp, sqrt
from pathlib import Path
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.opponent_components import checked_scores
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import draft_squad
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked
from research.tools.joint_score_ownership import act, score
from research.tools.opponent_components import context_coverage
from research.tools.outfield_event_ensemble import single_stats
from research.tools.position_event_forecasts import GOAL_POINTS

MODELS = ("recent_five", "direct", "match_first")
VENUE_MATCHES = 5
ROLE_PRIOR_MINUTES = 450
TEAM_MINUTES = 990


def team_rates(fixtures, scores, target):
    if not target:
        return {}
    target_week = min(f.week for f in target)
    league, attacking, defending = defaultdict(list), defaultdict(list), defaultdict(list)
    for fid, (home_goals, away_goals) in scores.items():
        f = fixtures[fid]
        if f.week >= target_week:
            raise ValueError("Team scoring history must precede the target round")
        for club, venue, goals, against in ((f.home, True, home_goals, away_goals),
                                            (f.away, False, away_goals, home_goals)):
            league[venue].append(goals)
            attacking[club, venue].append(goals)
            defending[club, venue].append(against)
    if not league[True] or not league[False]:
        return {}

    def shrink(values, prior):
        return (sum(values) + VENUE_MATCHES * prior) / (len(values) + VENUE_MATCHES)

    result = {}
    for f in target:
        for club, home, opponent in ((f.home, True, f.away), (f.away, False, f.home)):
            prior = mean(league[home])
            attack = shrink(attacking[club, home], prior)
            defense = shrink(defending[opponent, not home], prior)
            result[f.fixture_id, club] = (sqrt(attack * defense), prior)
    return result


def allocate_goals(team_total, player_rates):
    """Conserve the team total without overassigning sparse lineups.

    An explicit unallocated share allows for unsupported players. Team
    scores may include own goals. The minutes fraction is a coverage cap, not a lineup simulator.
    """
    weighted = {pid: minutes * rate for pid, (minutes, rate) in player_rates.items()}
    weight_sum = sum(weighted.values())
    if weight_sum <= 0:
        return {}
    coverage = min(1, sum(minutes for minutes, _ in player_rates.values()) / TEAM_MINUTES)
    return {pid: team_total * coverage * weight / weight_sum for pid, weight in weighted.items()}


def historical_goals(snapshot, captures, players, labels, fixtures):
    raw = {}
    for name, (body, _) in captures.items():
        if name.startswith("raw_event_"):
            raw.update(single_stats(body))
    squads = {}
    context_coverage(snapshot, json.loads(captures["raw_bootstrap"][0]), match_squads=squads)
    individual, population = defaultdict(list), defaultdict(list)
    for label in labels:
        key = label.player_id, label.fixture_id
        player = players[label.player_id]
        f = fixtures[label.fixture_id]
        goals = raw.get(key, {}).get("goals_scored")
        if (type(goals) is not int or goals < 0 or f.kickoff_at is None
                or not before_deadline(f.kickoff_at, label.available_at)):
            continue
        if label.minutes > 0 and squads.get(f.fixture_id, {}).get(player.player_id) != {player.club}:
            continue
        if label.minutes == 0 and goals:
            raise ValueError("Goals with no played minutes")
        sample = (f.kickoff_at, f.fixture_id, label.minutes, goals)
        individual[player.player_id].append(sample)
        if label.minutes:
            population[player.position].append(sample)
    return individual, population


def projections(snapshot, captures, baseline):
    players = {p.player_id: p for p in snapshot.players}
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    target = [f for f in fixtures.values() if f.week == snapshot.week and f.kickoff_at
              and before_deadline(snapshot.deadline, f.kickoff_at)]
    counts = Counter(club for f in target for club in (f.home, f.away))
    rates = team_rates(fixtures, checked_scores(snapshot, captures), target)
    labels = usage_labels(snapshot, captures)
    usage = forecast_usage(snapshot, labels)
    individual, population = historical_goals(snapshot, captures, players, labels, fixtures)
    residual = {}
    for row in snapshot.history:
        if (snapshot.week - 5 <= row.week < snapshot.week
                and before_deadline(row.available_at, snapshot.deadline)):
            residual.setdefault(row.player_id, defaultdict(list))[row.week].append(row.fixture_id)
    points = {row.player.player_id: row.weekly_points[0] for row in baseline}
    club_players, estimates = defaultdict(dict), {}
    for f in target:
        for player in players.values():
            pid = player.player_id
            if (player.club not in (f.home, f.away) or counts[player.club] != 1
                    or points[pid] is None or not population[player.position] or (pid, f.fixture_id) not in usage):
                continue
            minutes = usage[pid, f.fixture_id]["last_five_shrunk"]["expected_minutes"]
            sample = sorted(individual[pid])[-5:]
            pooled = population[player.position]
            prior = sum(s[3] for s in pooled) / sum(s[2] for s in pooled)
            rate = (sum(s[3] for s in sample) + ROLE_PRIOR_MINUTES * prior) / (
                sum(s[2] for s in sample) + ROLE_PRIOR_MINUTES
            )
            club_players[f.fixture_id, player.club][pid] = minutes, rate
            observed = {s[1]: s[3] for s in sample}
            rows = residual.get(pid, {})
            expected_ids = [fid for fids in rows.values() for fid in fids]
            only_single = all(len(fids) == 1 for fids in rows.values())
            recent_goals = (mean(observed[fid] for fid in expected_ids) if only_single and expected_ids
                            and all(fid in observed for fid in expected_ids) else None)
            estimates[pid] = {"fixture": f.fixture_id, "direct": minutes * rate,
                              "recent_goal_component": recent_goals, "minutes": minutes}
    for key, pool in club_players.items():
        if key not in rates:
            continue
        for pid, allocated in allocate_goals(rates[key][0], pool).items():
            estimates[pid]["match_first"] = allocated
    return estimates, rates


def point_vectors(baseline, estimates, policy):
    changed = []
    for row in baseline:
        pid = row.player.player_id
        entry = estimates.get(pid, {})
        old = entry.get("recent_goal_component")
        score = row.weekly_points[0]
        if policy in entry and old is not None and score is not None:
            score += GOAL_POINTS[row.player.position] * (entry[policy] - old)
            row = replace(row, weekly_points=(score, *row.weekly_points[1:]))
        changed.append(row)
    return tuple(changed)


def evaluate(snapshot, estimates, rates, receipts):
    labels = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
    market = {p.player_id: p for p in snapshot.players}
    events = single_stats(receipts["event"][0])
    player_rows, team_rows = defaultdict(list), []
    for pid, forecasts in estimates.items():
        key = pid, forecasts["fixture"]
        actual = events.get(key, {}).get("goals_scored")
        if pid in labels.players and type(actual) is int and "match_first" in forecasts:
            for role in ("all", market[pid].position):
                player_rows[role].append((actual, forecasts["direct"], forecasts["match_first"]))
    for f in json.loads(receipts["fixtures"][0]):
        fid = f["id"]
        frozen = next((row for row in snapshot.fixtures if row.fixture_id == fid), None)
        if (f["event"] != snapshot.week or f["finished"] is not True or
                frozen is None or (frozen.week, frozen.home, frozen.away) != (f["event"], f["team_h"], f["team_a"])):
            continue
        for side in ("h", "a"):
            key = fid, f[f"team_{side}"]
            if key in rates:
                value, baseline = rates[key]
                team_rows.append((f[f"team_{side}_score"], baseline, value))

    def scores(rows):
        if not rows:
            return {"n": 0}
        return {"n": len(rows), "baseline_mae": mean(abs(truth - a) for truth, a, _ in rows),
                "match_first_mae": mean(abs(truth - b) for truth, _, b in rows),
                "baseline_goal_brier": mean((1 - exp(-a) - (truth > 0))**2 for truth, a, _ in rows),
                "match_first_goal_brier": mean((1 - exp(-b) - (truth > 0))**2 for truth, _, b in rows)}
    return {"team_goal_metrics": scores(team_rows),
            "player_goal_metrics": {k: scores(v) for k, v in sorted(player_rows.items())}}, labels


def run():
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    result, states = {}, {}
    prior = None
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        if prior is not None and (snapshot.season != prior.season or snapshot.week != prior.week + 1
                                  or not before_deadline(prior.deadline, snapshot.players_captured_at)
                                  or not before_deadline(prior.deadline, snapshot.fixtures_captured_at)):
            raise ValueError("Ownership replay requires consecutively refreshed market receipts")
        prior = snapshot
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        baseline, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        estimates, rates = projections(snapshot, captures, baseline)
        if not states:
            initial = draft_squad(baseline, 1000)
            states = dict.fromkeys(MODELS, initial)
        decisions = {}
        for model in MODELS:
            vectors = baseline if model == "recent_five" else point_vectors(baseline, estimates, model)
            states[model], decisions[model] = act(snapshot, vectors, states[model], rules)
        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        evaluation, labels = evaluate(snapshot, estimates, rates, checked)
        result[snapshot.week] = {
            "archive_sha256": digest, "settlement_sha256": checked["event"][1].digest,
            "players_with_goal_replacement": sum(e["recent_goal_component"] is not None for e in estimates.values()),
            **evaluation,
            "decisions": {name: {"captain": row["captain"], "xi": row["xi"], "incoming": row["incoming"],
                                 "outgoing": row["outgoing"], "bank_tenths": row["after"]["bank_tenths"],
                                 "result": score(row, labels)} for name, row in decisions.items()}
        }
    return {"classification": "Exploratory already-observed archived origins; no model promotion",
            "configuration": {"venue_prior_matches": VENUE_MATCHES, "role_prior_minutes": ROLE_PRIOR_MINUTES},
            "origins": result}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
