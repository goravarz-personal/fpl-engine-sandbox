from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fpl_engine.decision_audit import common_continuation, scenario_audit
from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.forecast import Forecast, Player
from fpl_engine.planning import Sequence
from fpl_engine.scoring import Outcome
from fpl_engine.transfers import SquadState, TransferDecision


class DecisionAuditTests(unittest.TestCase):
    def test_rolling_challenger_can_differ_without_changing_baseline(self):
        saved = SquadState((), 50, 2)
        spent = SquadState((), 40, 1)
        holds = TransferDecision((), (), saved, 0, ((1,),), 8)
        buys = TransferDecision((2,), (1,), spent, 0, ((2,),), 10)
        forecast = tuple(Forecast(Player(p, 3, "FWD", 50), (3, q))
                         for p, q in ((1, 12), (2, 8)))
        snapshot = DeadlineSnapshot(15, None, None, None, (), (), frozenset(), ())
        rules = SimpleNamespace(free_transfer_cap=5, hit_cost=4)
        with patch("fpl_engine.decision_audit.plan_sequence", side_effect=[
            Sequence((holds,), 24), Sequence((buys,), 16)
        ]) as replan, patch("fpl_engine.decision_audit.select_captains", side_effect=[(1, 2), (2, 1)]):
            report = common_continuation({"hold": {"expected_net": 8}, "buy": {"expected_net": 10}},
                                         {"hold": holds, "buy": buys}, "buy", forecast, snapshot, rules)
        self.assertEqual(report["baseline"], "buy")
        self.assertEqual(report["rolling_challenger"], "hold")
        self.assertEqual(report["alternatives"]["hold"]["cumulative_expected_net"], 32)
        self.assertEqual(replan.call_args_list[0].args[1], saved)
        self.assertEqual(replan.call_args_list[1].args[1], spent)
        self.assertTrue(all(call.kwargs["free_only"] for call in replan.call_args_list))

    def test_risk_audit_uses_shared_scenarios_and_real_autosub_scoring(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        outcomes = {p: Outcome(role, 2, True) for p, role in enumerate(positions)}
        outcomes[7] = Outcome("MID", 0, False)
        outcomes[8] = Outcome("MID", 7, True)
        txi = (0, 2, 3, 4, 5, 6, 7, 9, 10, 12, 13)
        row = {"status": "feasible", "xi": txi, "bench": [1, 11, 8, 14],
               "captain": 7, "vice": 9, "hits": 0}
        with patch("fpl_engine.decision_audit.simulate_gameweek", return_value=((1, outcomes),)) as sim:
            audit = scenario_audit(None, {"hold": row}, "hold", draws=1)
        self.assertEqual(audit["alternatives"]["hold"]["mean_net"], 24)
        self.assertEqual(audit["baseline_squad_challenger"]["bench_increment"], 5)
        self.assertEqual([call.kwargs["seed"] for call in sim.call_args_list], [42, 43])
