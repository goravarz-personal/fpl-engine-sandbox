from datetime import datetime, timedelta, timezone
from email.message import Message
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from fpl_engine.live import LiveFeed, freeze_live_plan


class LiveTests(unittest.TestCase):
    def test_authenticated_gets_feed_prospective_freeze(self):
        now = datetime.now(timezone.utc)
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        data = (
            {"week": 38, "players": [
                {"player_id": i, "club": i // 3, "position": pos, "price_tenths": 50}
                for i, pos in enumerate(roles)]},
            {"covered_weeks": [38], "fixtures": []},
            {"through_week": 37, "observations": []},
        )
        responses = []
        for item in data:
            response = MagicMock()
            response.status = 200
            response.headers = Message()
            response.headers["Content-Type"] = "application/json"
            response.read.return_value = json.dumps({"season": "test", **item}).encode()
            response.__enter__.return_value = response
            responses.append(response)
        with TemporaryDirectory() as directory, patch("fpl_engine.live.build_opener") as opener:
            opener.return_value.open.side_effect = responses
            path = Path(directory) / "recommendation.json"
            digest = freeze_live_plan(
                path, feed=LiveFeed("https://feed.example/snapshots"), token="test-token",
                deadline=now + timedelta(hours=1), season="test", week=38,
                model_revision="test-revision", squad=None, draft_budget_tenths=1000,
                horizon=8, capture_directory=Path(directory) / "captures",
                benchmark_destination=Path(directory) / "benchmark.json", benchmark_policy="matched_lag",
            )
            self.assertEqual(digest, sha256(path.read_bytes()).hexdigest())
            record = json.loads(path.read_bytes())
            self.assertEqual(len(record["starters"]), 11)
            benchmark = json.loads((Path(directory) / "benchmark.json").read_bytes())
            self.assertEqual(benchmark["policy"], "matched_lag")
            self.assertEqual(benchmark["input_digests"], record["input_digests"])
            self.assertEqual(benchmark["initial_state_sha256"], record["initial_state_sha256"])
            self.assertEqual(benchmark["forecast_prior_fixtures"], 0)
            self.assertEqual(record["forecast_prior_fixtures"], 6)
            self.assertEqual(record["incoming"], [])
            self.assertEqual(record["expected_net_points"], 0)
            manifest = json.loads((Path(directory) / "captures" / "manifest.json").read_bytes())
            self.assertEqual(manifest["players"]["sha256"], record["input_digests"][0])
            self.assertNotIn("test-token", path.read_text())
            requests = [call.args[0] for call in opener.return_value.open.call_args_list]
            self.assertEqual([request.get_method() for request in requests], ["GET"] * 3)
            self.assertEqual([r.full_url.rsplit("/", 1)[-1] for r in requests],
                             ["players.json", "fixtures.json", "history.json"])
            self.assertTrue(all(r.get_header("Authorization") == "Bearer test-token" for r in requests))

    def test_rejects_cleartext_and_expired_feed_before_network_call(self):
        now = datetime.now(timezone.utc)
        with patch("fpl_engine.live.build_opener") as opener:
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                LiveFeed("http://feed.example").capture("test", 1, now, "token")
            with self.assertRaisesRegex(ValueError, "deadline"):
                LiveFeed("https://feed.example").capture("test", 1, now - timedelta(seconds=1), "token")
            opener.assert_not_called()

    def test_role_trial_freezes_shared_resources_and_distinct_model_settings(self):
        from fpl_engine.chips import ChipRules, SeasonRules
        from fpl_engine.snapshots import CaptureEvidence
        from fpl_engine.transfers import SquadState

        now = datetime.now(timezone.utc)
        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        rows = [{"player_id": i, "club": i // 3, "position": role, "price_tenths": 50}
                for i, role in enumerate(roles)]
        data = {
            "players": {"week": 38, "players": rows},
            "fixtures": {"covered_weeks": [38], "fixtures": [
                {"fixture_id": 38, "week": 38, "home": 4, "away": 5},
            ]},
            "history": {"through_week": 37, "observations": [
                {"player_id": i, "position": "FWD", "fixture_id": week,
                 "week": week, "points": 5 if week >= 35 else 0, "appeared": True}
                for i in range(12, 15) for week in range(33, 38)
            ]},
        }
        receipts = {}
        for name, item in data.items():
            payload = json.dumps({"season": "test", **item}).encode()
            digest = sha256(payload).hexdigest()
            receipts[name] = payload, CaptureEvidence("test", digest, digest, now, now, "test")
        with TemporaryDirectory() as directory:
            path = Path(directory)
            candidate_path, benchmark_path = path / "candidate.json", path / "benchmark.json"
            freeze_live_plan(
                candidate_path, feed=MagicMock(capture=MagicMock(return_value=receipts)), token=None,
                deadline=now + timedelta(hours=1), season="test", week=38, model_revision="test",
                squad=SquadState(tuple((i, 50) for i in range(15)), 0, 0), horizon=1,
                rules=SeasonRules("test", "test", 38, 5, 4, ChipRules((), True)),
                benchmark_destination=benchmark_path, benchmark_policy="matched_lag",
                prior_fixtures=0, free_only=True, role_window_trial=True,
            )
            candidate = json.loads(candidate_path.read_bytes())
            benchmark = json.loads(benchmark_path.read_bytes())
            for key in ("input_digests", "initial_state_sha256", "incoming", "hit_points", "chip"):
                self.assertEqual(candidate[key], benchmark[key])
            self.assertGreater(candidate["expected_net_points"], benchmark["expected_net_points"])
            self.assertEqual(candidate["player_forecasts"]["12"], 5)
            self.assertEqual(benchmark["player_forecasts"]["12"], 3)
            self.assertEqual(candidate["forecasting_settings"]["gameweek_form"], "role_windows")
            self.assertEqual(benchmark["forecasting_settings"]["gameweek_form"], "recent_five")
