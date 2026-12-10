from unittest import TestCase

from fpl_engine.scoring import Outcome
from research.tools.scored_deadline_replans import compare_settled


class ScoredDeadlineReplansTests(TestCase):
    def test_missing_realized_outcomes_do_not_become_net_improvements(self):
        plan = {"status": "feasible", "xi": (1, 2), "bench": (), "captain": 1, "vice": 2}
        outcomes = {1: Outcome("MID", 0, False), 2: Outcome("FWD", 5, True)}
        policies = {"absent": plan | {"xi": (1, 3), "vice": 3}, "invalid": {"status": "infeasible"}}
        settled = compare_settled(plan, policies, outcomes)
        self.assertEqual(settled["hold"]["points"], 10)
        self.assertIsNone(settled["absent"]["net_delta_vs_hold"])
        self.assertIsNone(settled["invalid"]["net_delta_vs_hold"])
