from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.event_training import FEATURE_NAMES, event_row
from fpl_engine.forecast import Fixture, Observation, Player


class EventTrainingTests(unittest.TestCase):
    def test_binds_confirmed_target_to_origins_and_ignores_late_history(self):
        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        captured = deadline - timedelta(hours=1)
        kickoff = deadline + timedelta(hours=1)
        prior_kickoff = kickoff - timedelta(days=3)
        target = Observation(7, "DEF", 2, 13, 9, kickoff + timedelta(hours=3),
                             True, {"goals_scored": 1, "minutes": 90})
        capture = DeadlineSnapshot(
            13, deadline, captured, captured, (Player(7, 1, "MID", 50),),
            (Fixture(1, 12, 2, 1, prior_kickoff, True), Fixture(2, 13, 1, 2, kickoff, False)),
            frozenset({12, 13}), (Observation(7, "MID", 1, 12, 3, captured, True),
                                  Observation(7, "MID", 3, 12, 99, deadline, True)),
        )
        row = event_row(capture, target)
        features = dict(zip(FEATURE_NAMES, row.features))
        self.assertEqual(row.position, "MID")
        self.assertEqual(features["hours_since_confirmed_league_kickoff"], 72)
        self.assertEqual(features["prior_fixture_points_mean"], 3)
        self.assertEqual(row.targets["goals_scored"], 1)
        self.assertEqual(row.targets["fpl_points"], 9)
        with self.assertRaisesRegex(ValueError, "scheduled kickoff"):
            event_row(capture, replace(target, available_at=kickoff))

    def test_context_admission_checks_receipt_and_future_weather(self):
        from hashlib import sha256
        import json

        from fpl_engine.context_inputs import load_context
        from fpl_engine.snapshots import CaptureEvidence

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        capture = deadline - timedelta(hours=1)
        payload = {"season": "2026-27", "weather": [{
            "fixture_id": 2, "issued_at": capture.isoformat(), "temperature_c": 8, "wind_kph": 12,
        }]}

        def load():
            body = json.dumps(payload).encode()
            record = CaptureEvidence("fixture", "version", sha256(body).hexdigest(),
                                     capture, capture, "verified fixture receipt")
            return load_context(body, record, season="2026-27", deadline=deadline)

        context = load()
        self.assertEqual(context.weather[0].temperature_c, 8)
        kickoff = deadline + timedelta(hours=1)
        snapshot = DeadlineSnapshot(
            13, deadline, capture, capture, (Player(7, 1, "MID", 50),),
            (Fixture(2, 13, 1, 2, kickoff, False),), frozenset({13}), (),
        )
        label = Observation(7, "MID", 2, 13, 9, kickoff + timedelta(hours=3), True)
        self.assertEqual(event_row(snapshot, label, context=context).features[-2:], (8, 12))
        payload["weather"][0]["issued_at"] = deadline.isoformat()
        with self.assertRaisesRegex(ValueError, "after its capture"):
            load()
