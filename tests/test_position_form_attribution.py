import unittest

from fpl_engine.scoring import Outcome
from research.tools.form_decisions import lineup
from research.tools.position_form_attribution import armband_crossover, attribution, form_estimates


class PositionFormAttributionTests(unittest.TestCase):
    def test_peer_prior_excludes_player_and_recent_rounds(self):
        def history(points, role):
            return {week: [{"time": week, "position": role, "total_points": score}]
                    for week, score in enumerate(points, 1)}

        forecasts = form_estimates({
            1: history([100] + [2] * 5, "MID"),
            2: history([4] + [20] * 5, "MID"),
            3: history([30] * 6, "DEF"),
        })
        self.assertEqual(forecasts[1][1], {"recent_five": 2, "own_older": 38.75, "position_older": 2.75})
        self.assertEqual(forecasts[3][1]["position_older"], 30)

    def test_attribution_reconciles_autosub_and_role_totals(self):
        roles = ("GK", "GK", *["DEF"] * 5, *["MID"] * 5, *["FWD"] * 3)
        owned = dict(enumerate(roles))
        expected = {pid: 15 - pid for pid in owned}
        actual = {pid: Outcome(role, 0 if pid == 0 else 2, pid != 0) for pid, role in owned.items()}
        score = attribution(owned, lineup(owned, expected), actual)
        self.assertEqual(score["autosub"], 2)
        self.assertEqual(score["net"], score["xi"] + score["autosub"] + score["captain"])
        self.assertEqual(score["net"], sum(score["roles"].values()))

    def test_crossover_sums_to_exact_points_difference(self):
        roles = ("GK", "GK", *["DEF"] * 5, *["MID"] * 5, *["FWD"] * 3)
        owned = dict(enumerate(roles))
        projections = {"recent_five": {pid: 15 - pid for pid in owned},
                       "own_older": {pid: pid for pid in owned}}
        plans = {name: lineup(owned, pred) for name, pred in projections.items()}
        actual = {pid: Outcome(role, pid - 2, pid > 0) for pid, role in owned.items()}
        baseline = attribution(owned, plans["recent_five"], actual)["net"]
        candidate = attribution(owned, plans["own_older"], actual)["net"]
        self.assertEqual(sum(armband_crossover(plans, projections, actual)["own_older"].values()),
                         candidate - baseline)
