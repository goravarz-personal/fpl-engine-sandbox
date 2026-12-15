"""Rehearse the weekly reporting schema on observed GW14 archives."""

import json

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW14, ROOT, SHA14
from research.tools.joint_score_distribution import read_checked
from research.tools.outfield_decision_sensitivity import run as forecasts
from research.tools.settle_full_forecast import checked_average, score_admitted


def run():
    market, _ = read_input_archive(GW14, SHA14)
    checked = read_checked(ROOT / "gw14-checked-receipts.zip")
    actual = checked_fixture_outcomes(market, checked, audit_same_round_kickoff_revision=True)
    # Exercise the serialized packet shape; this rehearsal claims no seal.
    serialized_forecast = json.loads(json.dumps(forecasts(common_tail=True, full_vectors=True)))
    report = score_admitted(serialized_forecast, actual)
    return {"classification": "Archived hypothetical reporting rehearsal; no prospective authorization",
            "market_sha256": SHA14, "checked_sha256": checked["event"][1].digest,
            "official_average_points": checked_average(checked["bootstrap"][0], 14),
            "decision_results": report["decisions"],
            "scored_error_count": {name: len(errors) for name, errors in report["player_errors"].items()}}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
