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
