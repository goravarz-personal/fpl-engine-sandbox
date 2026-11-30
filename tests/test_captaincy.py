from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.captaincy import select_captains
from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.forecast import Fixture, Forecast, Observation, Player


class CaptaincyTests(unittest.TestCase):
    def test_uses_predeadline_appearance_risk_and_vice_expected_points(self):
        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        players = (Player(1, 1, "MID", 50), Player(2, 2, "MID", 50))
        snapshot = DeadlineSnapshot(
            12, deadline, early, early, players, (Fixture(1, 12, 1, 2),),
            frozenset({12}),
            (Observation(1, "MID", 2, 11, 1, early, True),
             Observation(2, "MID", 2, 11, 0, early, False),
             Observation(2, "MID", 3, 11, 1, early, True),
             Observation(2, "MID", 4, 11, 1, deadline, True)),
        )
        predictions = (Forecast(players[0], (5,)), Forecast(players[1], (3,)))
        self.assertEqual(select_captains((1, 2), predictions, snapshot), (2, 1))
