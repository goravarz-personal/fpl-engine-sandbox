import unittest

from fpl_engine.forecast import Forecast, Player
from fpl_engine.scoring import Outcome, legal_formation
from research.tools.dream_team_benchmark import budget_squad, hindsight, realized, unrestricted


class DreamTeamBenchmarkTests(unittest.TestCase):
    def setUp(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        self.forecasts = tuple(Forecast(Player(i, i // 3, role, 50), (2,))
                               for i, role in enumerate(positions))
        self.outcomes = {row.player.player_id: Outcome(row.player.position, 2, True)
                         for row in self.forecasts}

    def test_unrestricted_and_budget_have_legal_xis_and_exact_oracle(self):
        xi = unrestricted(self.forecasts)
        squad = budget_squad(self.forecasts)
        self.assertTrue(legal_formation(xi["xi"], self.outcomes))
        self.assertTrue(legal_formation(squad["xi"], self.outcomes))
        self.assertEqual(squad["spent_tenths"], 750)
        self.assertEqual(len(squad["bench"]), 4)
        oracle = hindsight(self.forecasts, self.outcomes, budget_squad)
        self.assertEqual(oracle["status"], "certified_cohort_optimum")
        self.assertEqual(oracle["realized_points"], 24)

    def test_incomplete_squad_outcomes_are_not_zero_and_vice_scores(self):
        plan = budget_squad(self.forecasts)
        missing = self.outcomes.copy()
        del missing[plan["bench"][0]]
        self.assertEqual(realized(plan, missing)["status"], "missing_checked_players")
        captain = plan["captain"]
        self.outcomes[captain] = Outcome(self.outcomes[captain].position, 0, False)
        self.assertEqual(realized(plan, self.outcomes)["bonus_player"], plan["vice"])

    def test_owned_comparison_reconciles_hold_and_hindsight_with_hits_and_chip(self):
        from research.tools.dream_team_benchmark import owned_decision_report

        hold = budget_squad(self.forecasts)
        paid = hold | {"hits": 4, "chip": "triple_captain"}
        report = owned_decision_report({"hold": hold, "paid": paid}, "paid", self.outcomes)
        self.assertEqual(report["realized"]["points"], 22)
        self.assertEqual(report["realized_net_delta_vs_hold"], -2)
        self.assertEqual(report["best_checked_evaluated_action_hindsight_net"], 24)
        self.assertEqual(report["regret_to_best_checked_evaluated_action"], 2)
        missing = self.outcomes.copy()
        del missing[paid["bench"][0]]
        report = owned_decision_report({"hold": hold, "paid": paid}, "paid", missing)
        self.assertIsNone(report["realized_net_delta_vs_hold"])
        self.assertIsNone(report["best_checked_evaluated_action_hindsight_net"])
