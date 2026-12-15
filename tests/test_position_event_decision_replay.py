from unittest import TestCase

from fpl_engine.forecast import Forecast, Player
from research.tools.position_event_decision_replay import replace_common


class PositionEventDecisionReplayTests(TestCase):
    def test_common_support_preserves_availability_and_later_forecasts(self):
        baseline = tuple(Forecast(Player(pid, 1, "DEF", 50), (points, 3))
                         for pid, points in enumerate((4, 4, None), 1))
        neutral = {pid: {"recent_five": 2, "outfield_fixtures": [{"week": 14, "total_points": 3}]}
                   for pid in range(1, 4)}
        adjusted = {1: neutral[1] | {"outfield_fixtures": [{"week": 14, "total_points": 4}]},
                    2: neutral[2] | {"outfield_fixtures": [{"week": 14, "total_points": 4}] * 2},
                    3: neutral[3]}
        arms, support = replace_common(baseline, 14, neutral, adjusted)
        self.assertEqual(support, {"DEF": 1})
        self.assertEqual([r.weekly_points for r in arms["venue_event"]], [(6, 3), (4, 3), (None, 3)])
        self.assertEqual([r.weekly_points for r in arms["position_event"]], [(5, 3), (4, 3), (None, 3)])
        self.assertEqual(arms["keeper_opponent"], arms["position_event"])
        self.assertEqual(arms["outfield_opponent"], arms["venue_event"])

    def test_replay_effects_reconcile_to_realized_delta(self):
        import json
        from pathlib import Path

        path = Path("experiments/diagnostics/gw13-14-position-event-decision-replay.json")
        replay = json.loads(path.read_bytes())
        for origin in replay["origins"].values():
            effects = origin["common_start_attribution"]["effects"]
            results = origin["policies"]
            champion = results["recent_five"]["carried_net"]["points"]
            hold = origin["common_start_attribution"]["baseline_hold_realized"]["points"]
            factorial = origin["factorial_carried_net"]
            self.assertEqual(sum(factorial.values()),
                             results["venue_event"]["carried_net"]["points"]
                             - results["position_event"]["carried_net"]["points"])
            for name, effect in effects.items():
                if effect.get("status") == "diverged_prior_ownership":
                    self.assertNotEqual(results[name]["carried"]["before"], results["recent_five"]["carried"]["before"])
                    continue
                total = results[name]["carried_net"]["points"]
                self.assertEqual(sum(v for k, v in effect.items() if k.startswith("ordered_")), total - champion)
                self.assertEqual(effect["net_delta_vs_common_hold"], total - hold)
