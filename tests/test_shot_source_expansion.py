import unittest
from datetime import datetime
from hashlib import sha256

from fpl_engine.forecast import before_deadline
from research.tools.shot_source_expansion import evidence_for


class ShotSourceExpansionTest(unittest.TestCase):
    def setUp(self):
        self.body = b"team-shot sample"
        self.receipt = {
            "url": "https://www.football-data.co.uk/mmz4281/2425/E0.csv",
            "http_status": 200,
            "received_at": "2026-12-08T04:55:00+00:00",
            "bytes": len(self.body),
            "sha256": sha256(self.body).hexdigest(),
        }

    def test_receipt_does_not_backdate_feature_availability(self):
        evidence = evidence_for(self.receipt, self.body)
        self.assertEqual(evidence.captured_at, evidence.available_at)
        self.assertFalse(before_deadline(evidence.available_at, datetime.fromisoformat("2025-05-25T12:00:00+00:00")))

    def test_changed_bytes_and_invalid_receipts_fail(self):
        with self.assertRaisesRegex(ValueError, "pinned source"):
            evidence_for(self.receipt, self.body.replace(b"shot", b"save"))
        with self.assertRaisesRegex(ValueError, "dated, successful"):
            evidence_for(self.receipt | {"received_at": "2026-12-08T04:55:00"}, self.body)
        with self.assertRaisesRegex(ValueError, "dated, successful"):
            evidence_for(self.receipt | {"http_status": 404}, self.body)
