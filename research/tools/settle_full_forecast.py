"""Score independently published full packets from checked official receipts."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.scoring import settle
from research.tools.full_forecast_packet import verify_provider
from research.tools.high_return_metrics import rank_metrics
from research.tools.packet_preflight import qualify


def score(packet, delivery, provider_response, checked_receipts, **identity):
    """Reject rehearsal, unverified provider evidence and mixed-origin labels."""
    attestation = verify_provider(packet, delivery, provider_response, **identity)
    with ZipFile(BytesIO(packet)) as archive, TemporaryDirectory() as directory:
        manifest = json.loads(archive.read("manifest.json"))
        qualification = qualify(packet) if manifest["schema"] == 2 else None
        forecasts = json.loads(archive.read("forecasts.json"))
        inputs = Path(directory) / "inputs.zip"
        inputs.write_bytes(archive.read("inputs.zip"))
        snapshot, _ = read_input_archive(inputs, manifest["sha256"]["inputs.zip"])
    outcomes = checked_fixture_outcomes(snapshot, checked_receipts)
    bootstrap, evidence = checked_receipts["bootstrap"]
    result = score_admitted(forecasts, outcomes) | {
        "attestation": attestation,
        "official_average_points": checked_average(bootstrap, snapshot.week),
        "official_average_source_sha256": evidence.digest,
    }
    if qualification is not None:
        result["qualification"] = qualification
    return result



def checked_average(bootstrap, week):
    """Report the published average only from an officially checked event."""
    events = [r for r in json.loads(bootstrap)["events"] if r["id"] == week]
    if len(events) != 1 or not (events[0]["finished"] and events[0]["data_checked"]):
        return None
    value = events[0].get("average_entry_score")
    return value if type(value) is int and value >= 0 else None


def score_admitted(forecasts, outcomes):
    """Apply common outcome coverage to every frozen decision."""
    policies = {name: {int(p): weeks[0] for p, weeks in values.items()}
                for name, values in forecasts["full_vectors"].items()}
    stats = rank_metrics(policies, {p: row.points for p, row in outcomes.players.items()},
                         {p: row.position for p, row in outcomes.players.items()}, outcomes.minutes)
    decisions = {}
    for name, plan in forecasts["decisions"]["1"].items():
        if not set(plan["xi"] + plan["bench"]) <= outcomes.players.keys():
            decisions[name] = {"status": "incomplete_checked_outcomes"}
            continue
        xi = tuple(plan["xi"])
        score = settle(xi, tuple(plan["bench"]), plan["captain"], plan["vice"], outcomes.players,
                       hit_points=plan["hits"])
        model = name.rsplit("_", 1)[0]
        expected = plan.get("cross_scores_gw14", {}).get(model)
        decisions[name] = {
            "expected_net_points": expected,
            "realized_minus_frozen_net": score.points - expected if expected is not None else None,
            "status": "scored", "net_points": score.points, "gross_points": score.points + plan["hits"], "hit_points": plan["hits"],
            "xi_points": sum(outcomes.players[p].points for p in xi),
            "captain_points": score.captain_bonus, "captain_player": score.bonus_player,
            "autosub_points": sum(outcomes.players[i].points - outcomes.players[o].points
                                  for o, i in score.substitutions), "substitutions": score.substitutions,
        }
    hold = decisions.get("recent_five_hold", {})
    for row in decisions.values():
        row["net_delta_vs_recent_five_hold"] = (row["net_points"] - hold["net_points"]
                                                if row["status"] == hold.get("status") == "scored" else None)
    player_errors = {}
    for name, projections in policies.items():
        player_errors[name] = {pid: {"expected": value, "actual": outcomes.players[pid].points,
                                     "signed_error": value - outcomes.players[pid].points}
                               for pid, value in sorted(projections.items())
                               if value is not None and pid in outcomes.players}
    return {"player_accuracy": stats, "player_errors": player_errors, "decisions": decisions,
            "unmatched_players": outcomes.excluded}
