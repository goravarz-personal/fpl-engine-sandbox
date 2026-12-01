from datetime import datetime, timedelta, timezone
from email.message import Message
import json
import unittest
from unittest.mock import MagicMock, patch

from fpl_engine.official import OfficialFeed
from fpl_engine.snapshots import load_deadline


class OfficialFeedTests(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime.now(timezone.utc) + timedelta(hours=1)
        previous = self.deadline - timedelta(days=7)
        year = previous.year
        self.season = f"{year}-{(year + 1) % 100:02d}"
        self.bootstrap = {
            "events": [
                {"id": 1, "deadline_time": previous.isoformat(), "finished": True, "data_checked": True},
                {"id": 2, "deadline_time": self.deadline.isoformat(), "finished": False, "data_checked": False, "is_next": True},
            ],
            "teams": [{"id": 1}, {"id": 2}],
            "elements": [{"id": 10, "team": 1, "element_type": 3, "now_cost": 55, "status": "a", "chance_of_playing_next_round": 75}],
        }
        self.fixtures = [
            {"id": 101, "event": 1, "team_h": 1, "team_a": 2},
            {"id": 102, "event": 2, "team_h": 2, "team_a": 1},
        ]
        self.live = {"elements": [{"id": 10, "explain": [{"fixture": 101, "stats": [
            {"identifier": "minutes", "value": 90, "points": 2},
            {"identifier": "goals_scored", "value": 1, "points": 5},
        ]}]}]}

    def responses(self):
        for data in (self.bootstrap, self.fixtures, self.live):
            response = MagicMock(status=200)
            response.headers = Message()
            response.headers["Content-Type"] = "application/json"
            response.read.return_value = json.dumps(data).encode()
            response.__enter__.return_value = response
            yield response

    def test_normalizes_assigned_fixtures_and_only_settled_event_explanations(self):
        with patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = list(self.responses())
            captures = OfficialFeed().capture(self.season, 2, self.deadline)
            snapshot = load_deadline(season=self.season, week=2, deadline=self.deadline, final_week=2,
                                     **{key: captures[key] for key in ("players", "fixtures", "history")})
        self.assertEqual(snapshot.players[0].price_tenths, 55)
        self.assertEqual(snapshot.players[0].next_availability, 0.75)
        self.assertTrue(snapshot.players[0].buyable)
        self.assertEqual(snapshot.history[0].points, 7)
        self.assertTrue(snapshot.history[0].appeared)
        self.assertEqual(snapshot.covered_weeks, {1, 2})
        self.assertIn("raw_event_1", captures)
        calls = [call.args[0] for call in opener.return_value.open.call_args_list]
        self.assertTrue(all(req.get_method() == "GET" and not req.has_header("Authorization") for req in calls))
        self.assertFalse(any("/event/2/" in req.full_url for req in calls))

    def test_rejects_unassigned_fixtures_and_wrong_deadline(self):
        self.fixtures[1]["event"] = None
        with patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = list(self.responses())
            with self.assertRaisesRegex(ValueError, "Unassigned"):
                OfficialFeed().capture(self.season, 2, self.deadline)
            opener.return_value.open.side_effect = list(self.responses())
            with self.assertRaisesRegex(ValueError, "does not match the official"):
                OfficialFeed().capture(self.season, 2, self.deadline + timedelta(minutes=1))

    def test_collects_settled_result_with_deadline_positions_and_digest(self):
        from hashlib import sha256

        from fpl_engine.official import official_outcomes

        elapsed = self.deadline - timedelta(hours=2)
        self.bootstrap["events"][1].update(deadline_time=elapsed.isoformat(),
                                           finished=True, data_checked=True)
        self.live["elements"][0]["stats"] = {
            "total_points": -1, "minutes": 0, "yellow_cards": 0, "red_cards": 1,
        }
        players = json.dumps({"season": self.season, "week": 2,
                              "players": [{"player_id": 10, "position": "FWD"}]}).encode()
        recommendation = {"season": self.season, "week": 2, "deadline": elapsed.isoformat(),
                          "starters": [10], "bench": [], "input_digests": [sha256(players).hexdigest()]}
        with patch("fpl_engine.official.build_opener") as opener:
            bootstrap, _, live = self.responses()
            opener.return_value.open.side_effect = [bootstrap, live]
            labels, receipts = official_outcomes(recommendation, players)
            self.assertEqual(labels["players"],
                             [{"player_id": 10, "position": "FWD", "points": -1, "appeared": True}])
            self.assertIn("event", receipts)
            with self.assertRaisesRegex(ValueError, "not bound"):
                official_outcomes(recommendation, players + b" ")
            self.bootstrap["events"][1]["data_checked"] = False
            bootstrap, _, _ = self.responses()
            opener.return_value.open.side_effect = [bootstrap]
            with self.assertRaisesRegex(ValueError, "not finalized"):
                official_outcomes(recommendation, players)

    def test_optional_next_event_guard_rejects_an_unrelated_round(self):
        self.bootstrap["events"][1]["is_next"] = False
        with patch("fpl_engine.official.build_opener") as opener:
            opener.return_value.open.side_effect = list(self.responses())
            with self.assertRaisesRegex(ValueError, "not the official next"):
                OfficialFeed(require_next=True).capture(self.season, 2, self.deadline)
