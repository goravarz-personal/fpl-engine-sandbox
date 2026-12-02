from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.football import Appointment, TeamReport, WeatherForecast, build_features


class FootballFeatureTests(unittest.TestCase):
    def test_filters_unavailable_appointments_reports_and_weather(self):
        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        historical = deadline - timedelta(days=3)
        publication = historical + timedelta(hours=2)
        report = TeamReport(1, 1, 2, "A", "B", historical, publication,
                            "4-3-3", frozenset({7}), (), frozenset({8}), ((7, 90),), 2, 1)
        forecast = WeatherForecast(2, publication, 7, 20)
        feature = build_features(
            deadline=deadline, kickoff=deadline + timedelta(hours=2), club=1, opponent=2,
            player=7, fixture_id=2, opposing_player=8,
            appointments=(Appointment(1, "A", historical, historical),
                          Appointment(2, "B", historical, historical),
                          Appointment(1, "C", historical + timedelta(days=1), deadline)),
            reports=(report, replace(report, fixture_id=3, published_at=deadline, goals=0),
                     replace(report, fixture_id=2)),
            weather=(forecast, replace(forecast, issued_at=deadline, temperature_c=2)),
        )
        self.assertEqual((feature.manager, feature.opposing_manager), ("A", "B"))
        self.assertEqual(feature.manager_head_to_head_points, 3)
        self.assertEqual(feature.formation, "4-3-3")
        self.assertEqual(feature.starts_fraction, 1)
        self.assertEqual(feature.opposing_player_minutes, 90)
        self.assertEqual(feature.minutes_last_seven_days, 90)
        self.assertEqual(feature.hours_since_played, 74)
        self.assertEqual(feature.weather, forecast)

        from fpl_engine.football import FOOTBALL_FEATURE_NAMES, model_features

        encoded = dict(zip(FOOTBALL_FEATURE_NAMES, model_features(feature)))
        self.assertEqual(encoded["hours_since_played"], 74)
        self.assertEqual(encoded["temperature_c"], 7)

    def test_official_schedule_load_uses_only_confirmed_past_kickoffs_for_rest(self):
        from datetime import datetime, timedelta, timezone

        from fpl_engine.evaluation import DeadlineSnapshot
        from fpl_engine.football import official_fixture_load
        from fpl_engine.forecast import Fixture

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        target = deadline + timedelta(hours=1)
        prior = target - timedelta(days=3)
        fixtures = (Fixture(1, 12, 1, 2, prior, True),
                    Fixture(2, 12, 1, 3, prior + timedelta(hours=12), False),
                    Fixture(3, 13, 1, 3, target, False),
                    Fixture(4, 14, 2, 1, target + timedelta(days=4), False))
        snapshot = DeadlineSnapshot(13, deadline, deadline - timedelta(hours=1),
                                    deadline - timedelta(hours=1), (), fixtures, frozenset({12, 13, 14}), ())
        self.assertEqual(official_fixture_load(snapshot, 1), (72, 2))

    def test_appointments_apply_predeadline_corrections_before_effective_date_filter(self):
        from fpl_engine.football import known_appointments

        deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
        early = deadline - timedelta(days=3)
        base = Appointment(1, "A", early, early, "a")
        moved = replace(base, effective_at=deadline + timedelta(days=1),
                        published_at=deadline - timedelta(hours=1))
        late = replace(moved, effective_at=early, published_at=deadline)
        self.assertEqual(known_appointments((late, moved, base), deadline), ())
        self.assertEqual(known_appointments((late, base), deadline), (base,))
        self.assertEqual(known_appointments((base, replace(moved, withdrawn=True)), deadline), ())
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            known_appointments((base, replace(base, manager="B")), deadline)

    def test_usage_coverage_counts_appearances_and_substitutions_within_manager_sample(self):
        deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
        early = deadline - timedelta(days=2)
        base = TeamReport(1, 1, 2, "A", "B", early, early + timedelta(hours=2),
                          "4-3-3", frozenset({7}), (), frozenset(), ((7, 90),), 1, 0)
        substitute = replace(base, fixture_id=2, starters=frozenset(),
                             player_minutes=((7, 15),), substitute_minutes=((7, 75),))
        missing = replace(base, fixture_id=3, starters=frozenset(), player_minutes=())
        args = dict(deadline=deadline, kickoff=deadline + timedelta(hours=1), club=1,
                    opponent=2, fixture_id=8, opposing_player=None, appointments=(), weather=(),
                    reports=(base, substitute, missing))
        feature = build_features(**args, player=7)
        self.assertEqual((feature.observed_appearances, feature.observed_substitution_times), (2, 1))
        self.assertEqual(feature.observed_start_fraction, 0.5)
        self.assertIsNone(build_features(**args, player=99).observed_start_fraction)

    def test_weather_selection_uses_receipt_when_issue_time_is_unknown(self):
        deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        lagged = WeatherForecast(1, early - timedelta(hours=1), 2, 4)
        current = WeatherForecast(1, None, 6, 10, received_at=early)
        too_late = WeatherForecast(1, early, 9, 5, received_at=deadline)
        features = build_features(deadline=deadline, kickoff=deadline + timedelta(hours=1),
                                  club=1, opponent=2, player=1, fixture_id=1, opposing_player=None,
                                  appointments=(), reports=(), weather=(lagged, current, too_late))
        self.assertEqual(features.weather, current)
        self.assertIsNone(features.weather.issued_at)
