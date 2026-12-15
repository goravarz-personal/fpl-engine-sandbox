"""Compare goal forecast construction on identical checked markets and legal resources."""

import json
from pathlib import Path

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import draft_squad
from research.tools.dream_team_benchmark import budget_squad, expected, realized, unrestricted
from research.tools.high_return_metrics import rank_metrics
from research.tools.match_first_goals import (
    GW13, GW14, ROOT, SHA13, SHA14, act, evaluate, point_vectors, projections,
    read_checked, score,
)

MODELS = ("recent_five", "direct", "venue_opponent", "match_first")


def common_estimates(estimates, rates, players):
    result = {}
    for pid, row in estimates.items():
        rating = rates.get((row["fixture"], players[pid].club))
        if "match_first" in row and row["recent_goal_component"] is not None and rating and rating[1] > 0:
            result[pid] = row | {"venue_opponent": row["direct"] * rating[0] / rating[1]}
    return result


def cross_score(decision, forecast):
    picks = (*decision["xi"], decision["captain"])
    return sum(forecast[p] for p in picks) - decision["hit_points"] if all(
        forecast[p] is not None for p in picks) else None


def run():
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    origins, states = {}, {}
    previous = None
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        if previous and (
            snapshot.season != previous.season or snapshot.week != previous.week + 1
            or not before_deadline(previous.deadline, snapshot.players_captured_at)
            or not before_deadline(previous.deadline, snapshot.fixtures_captured_at)
        ):
            raise ValueError("Carried paths require consecutively refreshed markets")
        previous = snapshot
        raw = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, raw)
        baseline, *_ = operational_forecasts(snapshot, captures, raw, rules, 3)
        players = {p.player_id: p for p in snapshot.players}
        estimates, rates = projections(snapshot, captures, baseline)
        common = common_estimates(estimates, rates, players)
        vectors = {name: baseline if name == "recent_five" else point_vectors(baseline, common, name)
                   for name in MODELS}
        if not states:
            states = dict.fromkeys(MODELS, draft_squad(baseline, 1000))
        settled = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        _, labels = evaluate(snapshot, estimates, rates, settled)
        forecasts = {name: expected(rows) for name, rows in vectors.items()}
        outcomes = {pid: label.points for pid, label in labels.players.items()}
        ranking = rank_metrics(forecasts, outcomes, {pid: p.position for pid, p in players.items()},
                               labels.minutes)
        decisions = {}
        for name, rows in vectors.items():
            states[name], action = act(snapshot, rows, states[name], rules)
            xi = unrestricted(rows)
            draft = budget_squad(rows, snapshot)
            decisions[name] = {
                "carried": action, "carried_realized": score(action, labels),
                "cross_scored_net": {model: cross_score(action, forecast)
                                     for model, forecast in forecasts.items()},
                "unrestricted_xi": xi, "unrestricted_realized": realized(xi, labels.players),
                "budget_squad": draft, "budget_squad_realized": realized(draft, labels.players),
            }
        origins[snapshot.week] = {"admitted_goal_replacements": len(common), "ranking": ranking,
                                  "snapshot_sha256": digest, "decisions": decisions}
    return {"classification": "Exploratory observed markets and hypothetical ownership; no independent validation",
            "venue_opponent": "Direct scorer rate times shrunk team/opposition venue score relative to venue mean",
            "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
