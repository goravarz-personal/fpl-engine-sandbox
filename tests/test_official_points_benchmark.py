from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from types import SimpleNamespace
from unittest import TestCase

from fpl_engine.forecast import Forecast, Player
from fpl_engine.official import API
from fpl_engine.snapshots import CaptureEvidence
from research.tools.official_points_benchmark import official_vectors


class OfficialPointsBenchmarkTests(TestCase):
    def test_current_market_and_cutoff_are_required(self):
        deadline = datetime(2026, 12, 2, tzinfo=timezone.utc)
        person = Player(1, 2, "DEF", 45)
        snapshot = SimpleNamespace(week=14, deadline=deadline, players=(person,))
        event = {"id": 14, "is_next": True, "deadline_time": deadline.isoformat()}
        element = {"id": 1, "team": 2, "now_cost": 45, "ep_next": "2.5"}

        def run(*, row=element, target=event, received=deadline-timedelta(minutes=1), prior=4):
            raw = json.dumps({"events": [target], "elements": [row]}).encode()
            receipt = CaptureEvidence(API + "bootstrap-static/", "test", sha256(raw).hexdigest(),
                                      received, received, "fixture")
            result, _ = official_vectors(snapshot, (raw, receipt), (Forecast(person, (prior, 5)),))
            return result[0].weekly_points

        self.assertEqual(run(), (2.5, 5))
        self.assertEqual(run(prior=None), (None, 5))
        self.assertEqual(run(row=element | {"ep_next": None}), (None, 5))
        for kwargs in ({"row": element | {"team": 3}}, {"target": event | {"id": 13}},
                       {"received": deadline}, {"row": element | {"ep_next": "NaN"}}):
            with self.assertRaises(ValueError):
                run(**kwargs)
