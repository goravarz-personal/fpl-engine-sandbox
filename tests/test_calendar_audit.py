from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.calendar_audit import changes


class CalendarAuditTests(unittest.TestCase):
    def test_calendar_audit_detects_reassignment_to_another_gameweek(self):
        first = datetime(2026, 11, 30, tzinfo=timezone.utc)
        a = ("2026-27", "a", first, [{"id": 1, "event": 13, "kickoff_time": "old"}])
        b = ("2026-27", "b", first + timedelta(hours=1),
             [{"id": 1, "event": 15, "kickoff_time": "new"}])
        self.assertEqual(changes(a, b)["changes"], [
            {"fixture_id": 1, "old": (13, "old"), "new": (15, "new")},
        ])
        with self.assertRaisesRegex(ValueError, "chronological"):
            changes(b, a)
