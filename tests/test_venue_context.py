from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import unittest

from fpl_engine.context_inputs import fixture_venue
from fpl_engine.snapshots import CaptureEvidence


class VenueContextTests(unittest.TestCase):
    def test_fixture_binding_is_effective_at_kickoff_and_rejects_overlaps(self):
        deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
        kickoff = deadline + timedelta(hours=2)
        early = deadline - timedelta(hours=1)
        row = {"fixture_id": 10, "venue_id": "ground", "latitude": 51.5,
               "longitude": -0.1, "effective_from": deadline.isoformat()}

        def lookup(rows):
            payload = json.dumps({"season": "synthetic", "venues": rows}).encode()
            receipt = CaptureEvidence("synthetic", "v1", sha256(payload).hexdigest(),
                                      early, early, "synthetic receipt")
            return fixture_venue(payload, receipt, season="synthetic", fixture_id=10,
                                 kickoff=kickoff, deadline=deadline)

        self.assertEqual(lookup([row]).venue_id, "ground")
        with self.assertRaisesRegex(ValueError, "unique"):
            lookup([row, row | {"longitude": 0.1}])
        with self.assertRaisesRegex(ValueError, "unique"):
            lookup([row | {"effective_until": kickoff.isoformat()}])
        with self.assertRaisesRegex(ValueError, "coordinates"):
            lookup([row | {"latitude": 95}])
