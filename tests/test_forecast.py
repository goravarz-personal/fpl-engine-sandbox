from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.forecast import Fixture, Observation, Player, forecast


class ForecastTests(unittest.TestCase):
    def setUp(self):
        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        self.inputs = {
            "start_week": 12,
            "deadline": deadline,
            "players_captured_at": early,
            "fixtures_captured_at": early,
            "players": (Player(1, 1, "MID", 80), Player(2, 1, "MID", 45)),
            "fixtures": (Fixture(1, 12, 1, 2), Fixture(2, 12, 3, 1), Fixture(3, 15, 1, 2)),
            "covered_weeks": frozenset(range(12, 20)),
            "history": (
                Observation(1, "MID", 4, 11, 4, early),
                Observation(1, "MID", 5, 10, 0, early),
                Observation(1, "MID", 6, 11, 99, deadline),
                Observation(1, "MID", 7, 12, 99, early),
            ),
        }

    def test_horizons_count_fixtures_and_exclude_future_outcomes(self):
        known, new = forecast(**self.inputs)
        self.assertEqual(known.weekly_points, (4, 0, 0, 2, 0, 0, 0, 0))
        self.assertEqual(known.horizon_points, {3: 4, 5: 6, 6: 6, 8: 6})
        self.assertEqual(new.weekly_points, known.weekly_points)

    def test_missing_history_is_unknown_in_nonblank_weeks(self):
        self.inputs["history"] = ()
        result = forecast(**self.inputs)[0]
        self.assertEqual(result.weekly_points[:3], (None, 0, 0))
        self.assertIsNone(result.horizon_points[3])

    def test_rejects_late_capture_and_incomplete_schedule(self):
        with self.assertRaisesRegex(ValueError, "strictly precede"):
            forecast(**(self.inputs | {"fixtures_captured_at": self.inputs["deadline"]}))
        with self.assertRaisesRegex(ValueError, "complete forecast horizon"):
            forecast(**(self.inputs | {"covered_weeks": frozenset({12})}))

    def test_shrinkage_moves_sparse_high_scores_toward_position(self):
        from datetime import datetime, timedelta, timezone
        from fpl_engine.forecast import Fixture, Observation, Player, forecast

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        args = dict(
            start_week=38, deadline=deadline, players_captured_at=early,
            fixtures_captured_at=early, players=(Player(1, 1, "MID", 50),),
            fixtures=(Fixture(2, 38, 1, 2),), covered_weeks=frozenset({38}),
            history=(Observation(1, "MID", 1, 37, 12, early),
                     Observation(2, "MID", 1, 37, 0, early)),
        )
        self.assertEqual(forecast(**args)[0].weekly_points, (12,))
        self.assertAlmostEqual(forecast(**args, prior_fixtures=6)[0].weekly_points[0], 48 / 7)

    def test_availability_cap_adjusts_next_week_only_and_avoids_double_penalty(self):
        from datetime import datetime, timedelta, timezone

        from fpl_engine.forecast import Fixture, Observation, Player, forecast

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        inputs = dict(
            start_week=37, deadline=deadline, players_captured_at=early,
            fixtures_captured_at=early, players=(Player(1, 1, "MID", 50, next_availability=0.25),),
            fixtures=(Fixture(3, 37, 1, 2), Fixture(4, 38, 1, 2)),
            covered_weeks=frozenset({37, 38}),
            history=(Observation(1, "MID", 1, 35, 8, early, True),
                     Observation(1, "MID", 2, 36, 0, early, False)),
        )
        self.assertEqual(forecast(**inputs)[0].weekly_points, (4, 4))
        self.assertEqual(forecast(**inputs, availability_cap=True)[0].weekly_points, (2, 4))

    def test_club_game_limit_does_not_discount_immediate_double(self):
        from fpl_engine.forecast import Fixture, Forecast, Player, limit_to_club_games

        forecasts = (Forecast(Player(1, 1, "MID", 50), (8, 0, 4, 4)),
                     Forecast(Player(2, 2, "MID", 50), (2, 0, 2, 2)))
        fixtures = (Fixture(1, 13, 1, 2), Fixture(2, 13, 3, 1),
                    Fixture(3, 15, 1, 2), Fixture(4, 16, 2, 1))
        result = limit_to_club_games(forecasts, fixtures, 13, 3)
        self.assertEqual(result[0].weekly_points[:2], (8, 0))
        self.assertLess(result[0].weekly_points[2], 4)
        self.assertEqual(result[0].weekly_points[3], 0)

    def test_role_trial_aggregates_past_doubles_and_ignores_no_longer_available_results(self):
        deadline = self.inputs["deadline"]
        earlier = deadline - timedelta(hours=1)
        history = tuple(Observation(3, "FWD", i, i, i, earlier) for i in range(4, 12))
        history += (Observation(3, "FWD", 20, 10, 5, earlier),
                    Observation(3, "FWD", 21, 11, 100, deadline),
                    Observation(3, "FWD", 22, 12, 100, earlier))
        args = self.inputs | {
            "players": (Player(3, 1, "FWD", 50), Player(4, 1, "FWD", 50)),
            "fixtures": (Fixture(1, 12, 1, 2),), "history": history, "forecast_weeks": 1,
        }
        role, newcomer = forecast(**args, gameweek_form="role_windows")
        baseline, baseline_newcomer = forecast(**args, gameweek_form="recent_five")
        self.assertAlmostEqual(role.weekly_points[0], 35 / 3)
        self.assertEqual(baseline.weekly_points, (10,))
        self.assertEqual(newcomer, baseline_newcomer)
        with self.assertRaisesRegex(ValueError, "non-double"):
            forecast(**(args | {"fixtures": self.inputs["fixtures"]}), gameweek_form="role_windows")
