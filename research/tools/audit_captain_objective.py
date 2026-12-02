"""Compare planning objectives with one retained input set and no outcomes."""
import json
from pathlib import Path

from fpl_engine.forecast import forecast
from fpl_engine.planning import plan_sequence
from fpl_engine.settlement import archived_snapshot
from fpl_engine.transfers import SquadState

archive = Path("experiments/prospective/2026-27-gw13-matched-prior3")
_, digest, snapshot = archived_snapshot(archive)
state = json.loads(Path("experiments/protocols/gw15-matched-club-games.json").read_bytes())["squad"]
initial = SquadState(tuple(map(tuple, state["purchase_prices"])), state["bank_tenths"],
                     state["free_transfers"])
predictions = forecast(start_week=snapshot.week, deadline=snapshot.deadline,
                       players_captured_at=snapshot.players_captured_at,
                       fixtures_captured_at=snapshot.fixtures_captured_at, players=snapshot.players,
                       fixtures=snapshot.fixtures, history=snapshot.history,
                       covered_weeks=snapshot.covered_weeks, forecast_weeks=3)
results = {}
for captain in (False, True):
    sequence = plan_sequence(predictions, initial, 3, free_only=True, include_captain=captain)
    results["captain_proxy" if captain else "starting_xi_only"] = [
        {"incoming": row.incoming, "outgoing": row.outgoing, "hits": row.hit_points,
         "modeled_week_points": row.net_expected_points}
        for row in sequence.weeks
    ]
print(json.dumps({"classification": "Forecast-objective diagnostic on retained inputs; no outcomes",
                  "input_recommendation_sha256": digest, "results": results}, indent=2))
