from datetime import datetime
from hashlib import sha256
import json
import unittest

from research.tools.weekly_origin_readiness import report


class WeeklyOriginReadiness(unittest.TestCase):
    def test_pending_results_and_stale_receipt(self):
        event = {"id": 16, "is_next": True, "deadline_time": "2026-12-19T11:00:00Z",
                 "finished": False, "data_checked": False}
        past = event | {"id": 15, "is_next": False}
        payload = json.dumps({"events": [past, event]}).encode()
        digest = sha256(payload).hexdigest()
        result = report(payload, digest, datetime.fromisoformat("2026-12-15T02:40:10Z"))
        self.assertEqual(result["earlier_unchecked_weeks"], [15])
        self.assertFalse(result["authorization_asserted"])
        with self.assertRaisesRegex(ValueError, "stale"):
            report(payload, digest, datetime.fromisoformat(event["deadline_time"]))
        with self.assertRaisesRegex(ValueError, "digest"):
            report(payload, "0" * 64, datetime.fromisoformat("2026-12-15T02:40:10Z"))

    def test_role_preview_obeys_original_reservation_and_guard(self):
        from pathlib import Path
        from research.tools.weekly_origin_readiness import role_window_preview

        status = {"upcoming_week": 16, "official_deadline": "2026-12-19T11:00:00+00:00"}
        template = {"week": 15, "club_games": 5, "squad": {"bank_tenths": 129}}
        config = role_window_preview(status, template, Path("configs/official-2026-27.json"), "a" * 40)
        self.assertEqual(config["history_weeks"], 8)
        self.assertEqual(config["horizon"], 1)
        self.assertEqual(config["capture_window_hours"], 6)
        self.assertNotIn("club_games", config)
        self.assertEqual(template["week"], 15)
        with self.assertRaises(ValueError):
            role_window_preview(status | {"upcoming_week": 15}, template, Path("rules"), "a" * 40)

    def test_double_with_unknown_kickoff_disqualifies_complete_slate(self):
        from research.tools.weekly_origin_readiness import calendar_check

        status = {"upcoming_week": 16, "official_deadline": "2026-12-19T11:00:00Z"}
        ordinary = {"id": 1, "team_h": 1, "team_a": 2, "event": 16, "finished": False,
                    "kickoff_time": "2026-12-19T13:00:00Z"}
        duplicate = ordinary | {"id": 2, "kickoff_time": None}
        raw = json.dumps([ordinary, duplicate]).encode()
        result = calendar_check(status, raw, sha256(raw).hexdigest(),
                                datetime.fromisoformat("2026-12-15T02:40:10Z"), {1, 2})
        self.assertFalse(result["complete_single_fixture_slate"])
        self.assertEqual(result["double_clubs"], [1, 2])
        self.assertEqual(result["unknown_or_stale_kickoffs"], 1)
