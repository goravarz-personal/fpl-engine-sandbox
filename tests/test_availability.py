from datetime import datetime, timezone
from types import SimpleNamespace
import unittest

from fpl_engine.availability import operational_availability
from fpl_engine.forecast import Fixture, Forecast, Player


class AvailabilityTest(unittest.TestCase):
    def test_suspension_ends_between_double_fixtures(self):
        def utc(day):
            return datetime(2026, 12, day, 14, tzinfo=timezone.utc)

        players = tuple(Player(i, club, "MID", 50) for i, club in
                        ((1, 1), (2, 1), (3, 1), (4, 1), (5, 3), (6, 1)))
        snapshot = SimpleNamespace(week=14, deadline=utc(5), fixtures=(
            Fixture(1, 14, 1, 2, utc(6)), Fixture(2, 14, 2, 1, utc(9)),
            Fixture(3, 15, 2, 1, utc(12)),
        ))
        rows = [
            {"id": 1, "status": "s", "chance_of_playing_next_round": 0,
             "news": "Suspended until 8 Dec", "news_added": utc(2).isoformat()},
            {"id": 2, "status": "i", "chance_of_playing_next_round": 0,
             "news": "Thigh injury - Expected back 14 Dec", "news_added": utc(2).isoformat()},
            {"id": 3, "status": "d", "chance_of_playing_next_round": 50},
            {"id": 4, "status": "a", "chance_of_playing_next_round": None},
            {"id": 5, "status": "a", "chance_of_playing_next_round": 100},
            {"id": 6, "status": "s", "chance_of_playing_next_round": 0,
             "news": "Suspended until 8 Dec", "news_added": utc(5).isoformat()},
        ]
        vectors = tuple(Forecast(p, (8.0, 4.0) if p.club == 1 else (0.0, 0.0)) for p in players)
        adjusted, unavailable, returns = operational_availability(vectors, snapshot, {"elements": rows},
                                                                  utc(4), 3)
        self.assertEqual([row.weekly_points for row in adjusted],
                         [(4, 4), (None, None), (8, 4), (8, 4), (0, 0), (None, 4)])
        self.assertEqual(unavailable, {2, 6})
        self.assertEqual(returns, {1: "2026-12-08", 2: "2026-12-14"})
        self.assertTrue(adjusted[1].player.buyable)
