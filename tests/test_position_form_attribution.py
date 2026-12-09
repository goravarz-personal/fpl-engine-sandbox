import unittest

from fpl_engine.scoring import Outcome
from research.tools.position_form_attribution import attribution, form_estimates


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
        score = attribution(owned, expected, actual)
        self.assertEqual(score["autosub"], 2)
        self.assertEqual(score["net"], score["xi"] + score["autosub"] + score["captain"])
        self.assertEqual(score["net"], sum(score["roles"].values()))
