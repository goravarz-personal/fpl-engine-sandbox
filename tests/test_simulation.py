from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.forecast import Fixture, Observation, Player
from fpl_engine.scoring import Outcome
from fpl_engine.simulation import simulate_gameweek


class SimulationTests(unittest.TestCase):
    def test_seeded_double_and_blank_scenarios_exclude_late_results(self):
        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        players = (Player(1, 1, "MID", 50), Player(2, 2, "MID", 50))
        snapshot = DeadlineSnapshot(
            12, deadline, early, early, players,
            (Fixture(1, 12, 1, 3), Fixture(2, 12, 4, 1)), frozenset({12}),
            (Observation(1, "MID", 3, 11, 3, early, True),
             Observation(1, "MID", 4, 11, 0, early, False),
             Observation(1, "MID", 5, 11, 99, deadline, True)),
        )
        scenarios = simulate_gameweek(snapshot, draws=20, seed=2)
        self.assertEqual(scenarios, simulate_gameweek(snapshot, draws=20, seed=2))
        self.assertEqual({outcomes[1].points for _, outcomes in scenarios}, {0, 3, 6})
        self.assertTrue(all(outcomes[2] == Outcome("MID", 0, False) for _, outcomes in scenarios))

    def test_policy_draw_scoring_uses_chip_and_hits(self):
        from fpl_engine.simulation import score_policy_draws

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        earlier = deadline - timedelta(hours=1)
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        players = tuple(Player(i, 1, role, 50) for i, role in enumerate(roles))
        history = tuple(Observation(i, role, 1, 12, 2, earlier, True) for i, role in enumerate(roles))
        snapshot = DeadlineSnapshot(13, deadline, earlier, earlier, players,
                                    (Fixture(2, 13, 1, 2),), frozenset({13}), history)
        recommendation = {"week": 13, "starters": [0, 2, 3, 4, 7, 8, 9, 10, 11, 12, 13],
                          "bench": [1, 5, 6, 14], "captain": 7, "vice": 8,
                          "hit_points": 4, "chip": "triple_captain"}
        summary = score_policy_draws(snapshot, recommendation, draws=5, seed=42)
        self.assertEqual(summary, {"draws": 5, "seed": 42, "mean_net_points": 22,
                                   "p10": 22, "p50": 22, "p90": 22})

    def test_shared_ranks_keep_marginals_and_induce_teammate_dependence(self):
        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        earlier = deadline - timedelta(hours=1)
        players = (Player(1, 1, "MID", 50), Player(2, 1, "MID", 50),
                   Player(3, 2, "MID", 50))
        history = tuple(Observation(p.player_id, "MID", fixture, 12, points, earlier, bool(points))
                        for p in players for fixture, points in ((1, 0), (2, 8)))
        snapshot = DeadlineSnapshot(13, deadline, earlier, earlier, players,
                                    (Fixture(3, 13, 1, 2),), frozenset({13}), history)
        draws = simulate_gameweek(snapshot, draws=5000, seed=42, shared_club_rank=1)
        self.assertTrue(all(outcomes[1] == outcomes[2] for _, outcomes in draws))
        self.assertTrue(any(outcomes[1] != outcomes[3] for _, outcomes in draws))
        for player in players:
            mean = sum(weight * outcomes[player.player_id].points for weight, outcomes in draws)
            self.assertAlmostEqual(mean, 4, delta=0.2)
        with self.assertRaises(ValueError):
            simulate_gameweek(snapshot, draws=1, seed=42, shared_club_rank=1.1)

    def test_distribution_metrics_reward_marginal_accuracy_and_joint_structure(self):
        from math import sqrt
        from fpl_engine.simulation import compare_point_distributions

        first = ((0, 0), (2, 2))
        second = ((0, 2), (2, 0))
        report = compare_point_distributions(first, second, (0, 0))
        self.assertEqual(report["candidate"]["mean_crps"], 0.5)
        self.assertEqual(report["delta_mean_crps"], 0)
        self.assertAlmostEqual(report["delta_energy_score"], sqrt(2) - 2)
        self.assertEqual(compare_point_distributions(((0,),), ((1,),), (0,))["delta_mean_crps"], -1)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            compare_point_distributions(first, second, (0,))
