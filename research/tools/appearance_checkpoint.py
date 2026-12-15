"""Emit reproducible appearance coverage and fixed-decision forecasts."""
import json
from pathlib import Path

from fpl_engine.appearance_audit import chronological_audit, forecast_usage
from fpl_engine.decision_audit import scenario_audit
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from fpl_engine.usage_inputs import usage_labels


ROOT = Path("research/sources/official")
GW13 = ROOT / "2026-27-gw13-2026-12-01.zip"
GW14 = ROOT / "2026-27-gw14-2026-12-02.zip"
SHA13 = "0201c0dd799121b4d7ca5658e10756180118de3bf979739578a25e602d93863e"
SHA14 = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"


def run():
    comparison = chronological_audit(GW13, SHA13, GW14, SHA14)
    snapshot, captures = read_input_archive(GW14, SHA14)
    labels = usage_labels(snapshot, captures)
    forecasts = forecast_usage(snapshot, labels)
    squad = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    advice = advise(snapshot, captures, squad, profile)
    choice = advice["alternatives"][advice["recommendation"]]
    roles = {"captain": [choice["captain"]], "vice": [choice["vice"]], "bench": choice["bench"]}
    selected = {p for ids in roles.values() for p in ids}
    players = [dict(player_id=p, fixture=f, policies=prediction)
               for (p, f), prediction in forecasts.items() if p in selected]
    return {"classification": "Predeadline archived-input forecasting diagnostics, no settled comparison",
            "source_sha256": {13: SHA13, 14: SHA14}, "eligible_training_13": comparison["training_fixture_labels"],
            "eligible_training_14": len(labels), "gw14_forecast_fixture_rows": len(forecasts),
            "chronological_evaluation": comparison, "fixed_stable_roles": roles,
            "stable_expected_net": choice["expected_net"], "selected_usage_predictions": players,
            "selection_scoring_sensitivity": scenario_audit(snapshot, advice["alternatives"], advice["recommendation"])}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
