from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from research.tools.shot_armband_readiness import shot_support


class ShotArmbandReadinessTests(TestCase):
    def test_late_exposure_and_transfers_do_not_add_support(self):
        deadline = datetime(2026, 12, 5, tzinfo=timezone.utc)
        kickoff = deadline - timedelta(days=4)
        fixture = SimpleNamespace(fixture_id=88, week=12, kickoff_at=kickoff,
                                  home=4, away=5, finished=True)
        players = (SimpleNamespace(player_id=1, buyable=True, club=4),
                   SimpleNamespace(player_id=2, buyable=True, club=6))
        market = SimpleNamespace(deadline=deadline, week=13, fixtures=(fixture,), players=players)
        row = dict(available_at=deadline - timedelta(days=2), fixture=88, player=1,
                   week=12, kickoff=kickoff, club=4)
        self.assertEqual(shot_support(market, [row, row, row | {"player": 2}]), {1: {88}})
        self.assertEqual(shot_support(market, [row | {"available_at": deadline}]), {})
        with self.assertRaisesRegex(ValueError, "bind"):
            shot_support(market, [row | {"kickoff": kickoff - timedelta(hours=1)}])

    def test_unknown_second_fixture_does_not_turn_double_into_single(self):
        from research.tools.shot_armband_readiness import single_future_clubs

        deadline = datetime(2026, 12, 5, tzinfo=timezone.utc)
        known = SimpleNamespace(week=15, home=1, away=2, finished=False,
                                kickoff_at=deadline + timedelta(days=1))
        unknown = SimpleNamespace(week=15, home=1, away=3, finished=False, kickoff_at=None)
        origin = SimpleNamespace(week=15, deadline=deadline, covered_weeks={15}, fixtures=(known, unknown))
        self.assertEqual(single_future_clubs(origin), {2})
        origin.covered_weeks = set()
        self.assertEqual(single_future_clubs(origin), set())
