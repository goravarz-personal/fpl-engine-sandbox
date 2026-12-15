import json
from datetime import datetime, timedelta, timezone
from email.message import Message
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from fpl_engine.input_archive import capture_research_history, read_input_archive
from fpl_engine.official import OfficialFeed


class ResearchHistoryTests(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime.now(timezone.utc) + timedelta(hours=1)
        year = (self.deadline - timedelta(weeks=12)).year
        self.season = f"{year}-{(year + 1) % 100:02d}"
        self.events = [
            {"id": week, "deadline_time": (self.deadline - timedelta(weeks=13-week)).isoformat(),
             "finished": week < 13, "data_checked": week < 13, "is_next": week == 13}
            for week in range(1, 14)
        ]
        self.fixtures = [{"id": idx, "event": min(idx, 13), "team_h": home, "team_a": away,
                          "finished": idx < 13,
                          "kickoff_time": (self.deadline - timedelta(weeks=max(0, 13-idx))).isoformat()}
                         for idx, (home, away) in enumerate(permutations(range(1, 6), 2), 1)]

    def response(self, request, timeout):
        url = request.full_url
        if url.endswith("bootstrap-static/"):
            data = {"events": self.events, "teams": [{"id": club} for club in range(1, 6)],
                    "elements": [{"id": 1, "team": 1, "element_type": 3, "now_cost": 55, "status": "a"}]}
        elif url.endswith("fixtures/"):
            data = self.fixtures
        else:
            week = int(url.split("/")[-3])
            data = {"elements": [{"id": 1, "explain": [{"fixture": week, "stats": []}]}]}
        response = MagicMock(status=200)
        response.headers = Message()
        response.headers["Content-Type"] = "application/json"
        response.read.return_value = json.dumps(data).encode()
        response.__enter__.return_value = response
        return response

    def test_roundtrip_keeps_twelve_checked_raw_receipts_and_leaves_default_cap(self):
        with TemporaryDirectory() as dir_name, patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = self.response
            path = Path(dir_name) / "study.zip"
            result = capture_research_history(path, season=self.season, week=13, deadline=self.deadline)
            _, captures = read_input_archive(path, result["sha256"])
            self.assertTrue(all(f"raw_event_{w}" in captures for w in range(1, 13)))
            self.assertNotIn("raw_event_13", captures)
            with self.assertRaisesRegex(ValueError, "one and eight"):
                OfficialFeed(12).capture(self.season, 13, self.deadline)

    def test_rejects_incomplete_checked_window(self):
        self.events[4]["data_checked"] = False
        with TemporaryDirectory() as dir_name, patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = self.response
            path = Path(dir_name) / "study.zip"
            with self.assertRaisesRegex(ValueError, "all twelve rounds"):
                capture_research_history(path, season=self.season, week=13, deadline=self.deadline)
            self.assertFalse(path.exists())

    def test_guard_rejects_stale_or_early_request_before_network(self):
        with TemporaryDirectory() as dir_name, patch("fpl_engine.official.build_opener") as opener:
            path = Path(dir_name) / "study.zip"
            for deadline in (self.deadline - timedelta(hours=2), self.deadline + timedelta(hours=7)):
                with self.assertRaisesRegex(ValueError, "Outside research history"):
                    capture_research_history(path, season=self.season, week=13, deadline=deadline)
            opener.assert_not_called()

    def test_rejects_old_round_when_an_assigned_fixture_is_unfinished(self):
        self.fixtures[3]["finished"] = False
        with TemporaryDirectory() as dir_name, patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = self.response
            path = Path(dir_name) / "study.zip"
            with self.assertRaisesRegex(ValueError, "finished fixtures"):
                capture_research_history(path, season=self.season, week=13, deadline=self.deadline)
            self.assertFalse(path.exists())
