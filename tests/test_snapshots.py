from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import unittest

from fpl_engine.snapshots import CaptureEvidence, load_deadline


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        self.captured = self.deadline - timedelta(hours=1)
        self.inputs = {
            "season": "2026-27", "week": 12, "deadline": self.deadline,
            "players": self.capture({"week": 12, "players": []}),
            "fixtures": self.capture({"covered_weeks": list(range(12, 20)), "fixtures": []}),
            "history": self.capture({"through_week": 11, "observations": []}),
        }

    def capture(self, data):
        raw = json.dumps({"season": "2026-27", **data}).encode()
        evidence = CaptureEvidence("fixture source", "version", sha256(raw).hexdigest(),
                                   self.captured, self.captured, "test attestation")
        return raw, evidence

    def test_accepts_digest_bound_predeadline_capture(self):
        self.assertEqual(load_deadline(**self.inputs).week, 12)

    def test_rejects_changed_payload_and_postdeadline_publication(self):
        raw, evidence = self.inputs["fixtures"]
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            load_deadline(**(self.inputs | {"fixtures": (raw + b" ", evidence)}))
        late = replace(evidence, available_at=self.deadline)
        with self.assertRaisesRegex(ValueError, "before the deadline"):
            load_deadline(**(self.inputs | {"fixtures": (raw, late)}))

    def test_rejects_target_results_and_unassigned_fixture(self):
        with self.assertRaisesRegex(ValueError, "target or later"):
            load_deadline(**(self.inputs | {"history": self.capture({
                "through_week": 11, "observations": [{"week": 12}],
            })}))
        with self.assertRaisesRegex(ValueError, "covered gameweek"):
            load_deadline(**(self.inputs | {"fixtures": self.capture({
                "covered_weeks": [12], "fixtures": [{"home": 1, "away": 2, "week": 13}],
            })}))
