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
