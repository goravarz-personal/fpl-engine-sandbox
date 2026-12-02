from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import unittest

from fpl_engine.player_context import load_player_context, total_minutes
from fpl_engine.snapshots import CaptureEvidence


class PlayerContextTests(unittest.TestCase):
    def setUp(self):
        self.capture = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def load(self, **fields):
        payload = json.dumps({"season": "2026-27", **fields}).encode()
        evidence = CaptureEvidence("synthetic", "source-v1", sha256(payload).hexdigest(),
                                   self.capture, self.capture, "synthetic receipt")
        return load_player_context(payload, evidence, season="2026-27",
                                   deadline=self.capture + timedelta(hours=1))

    def test_requires_explicit_opposing_event_links(self):
        duel = {"fixture_id": 1, "interaction_id": "linked", "occurred_at": "2026-11-30T12:00:00Z",
                "participants": [{"club": 1, "player": 7, "source_event_id": "a"},
                                 {"club": 2, "player": 8, "source_event_id": "b"}]}
        self.assertEqual(self.load(duels=[duel])[0], (duel,))
        for invalid in (duel | {"interaction_id": ""}, duel | {"occurred_at": self.capture.isoformat()},
                        duel | {"participants": [duel["participants"][0]] * 2}):
            with self.assertRaises(ValueError):
                self.load(duels=[invalid])

    def test_workload_distinguishes_covered_zero_from_unknown(self):
        row = {"player": 7, "competition": "international", "coverage_start": "2026-11-24T00:00:00Z",
               "coverage_end": self.capture.isoformat(), "matches": []}
        _, coverage = self.load(workloads=[row])
        self.assertEqual(total_minutes(coverage, 7, "international", self.capture), 0)
        self.assertIsNone(total_minutes(coverage, 8, "international", self.capture))
        self.assertIsNone(total_minutes(coverage, 7, "international", self.capture, days=8))
        played = {"fixture_id": 2, "played_at": "2026-11-28T18:00:00Z", "minutes": 75}
        _, coverage = self.load(workloads=[row | {"matches": [played]}])
        self.assertEqual(total_minutes(coverage, 7, "international", self.capture), 75)
        with self.assertRaisesRegex(ValueError, "Invalid workload match"):
            self.load(workloads=[row | {"matches": [played | {"played_at": row["coverage_end"]}]}])
