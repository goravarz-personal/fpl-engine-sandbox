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
    result = score_admitted(forecasts, outcomes) | {"attestation": attestation}
    if qualification is not None:
        result["qualification"] = qualification
    return result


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
        decisions[name] = {
            "status": "scored", "net_points": score.points, "gross_points": score.points + plan["hits"], "hit_points": plan["hits"],
            "xi_points": sum(outcomes.players[p].points for p in xi),
            "captain_points": score.captain_bonus, "captain_player": score.bonus_player,
            "autosub_points": sum(outcomes.players[i].points - outcomes.players[o].points
                                  for o, i in score.substitutions), "substitutions": score.substitutions,
        }
    return {"player_accuracy": stats, "decisions": decisions,
            "unmatched_players": outcomes.excluded}
