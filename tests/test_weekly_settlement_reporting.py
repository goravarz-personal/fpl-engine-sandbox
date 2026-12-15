import json
from unittest import TestCase

from fpl_engine.fixture_outcomes import FixtureOutcomes
from fpl_engine.scoring import Outcome
from research.tools.settle_full_forecast import checked_average, score_admitted


class WeeklySettlementReportingTests(TestCase):
    def test_provisional_average_is_not_an_official_settled_average(self):
        event = {"id": 15, "finished": True, "data_checked": False, "average_entry_score": 52}
        self.assertIsNone(checked_average(json.dumps({"events": [event]}), 15))
        checked = event | {"data_checked": True}
        self.assertEqual(checked_average(json.dumps({"events": [checked]}), 15), 52)

    def test_checked_diagnostics_use_frozen_net_and_unmatched_stays_unknown(self):
        xi = list(range(1, 12))
        bench = [12, 13, 14, 15]
        roles = ["GK"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2 + ["GK", "DEF", "MID", "FWD"]
        players = {p: Outcome(role, 2, True) for p, role in enumerate(roles, 1)}
        forecasts = {"full_vectors": {"recent_five": {str(p): [3] for p in players} | {"99": [5]}},
                     "decisions": {"1": {"recent_five_hold": {
                         "xi": xi, "bench": bench, "captain": 2, "vice": 3, "hits": 0,
                         "cross_scores_gw14": {"recent_five": 36}}}}}
        result = score_admitted(forecasts, FixtureOutcomes(players, dict.fromkeys(players, 90), {}))
        self.assertEqual(result["decisions"]["recent_five_hold"]["realized_minus_frozen_net"], -12)
        self.assertEqual(result["decisions"]["recent_five_hold"]["net_delta_vs_recent_five_hold"], 0)
        self.assertEqual(result["player_errors"]["recent_five"][1]["signed_error"], 1)
        self.assertNotIn(99, result["player_errors"]["recent_five"])
