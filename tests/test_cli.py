from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fpl_engine.weekly import freeze_recommendation


class CLITests(unittest.TestCase):
    def test_report_cli_binds_outcomes_and_rejects_cross_week_labels(self):
        deadline = datetime(2025, 11, 1, tzinfo=timezone.utc)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            recommendation = root / "plan.json"
            with patch("fpl_engine.weekly.datetime") as clock:
                clock.now.return_value = deadline - timedelta(hours=1)
                digest = freeze_recommendation(
                    recommendation, season="test", week=1, deadline=deadline,
                    model_revision="test-revision", input_digests=("0" * 64,),
                    starters=(0, 2, 3, 4, 7, 8, 9, 10, 11, 12, 13),
                    bench=(1, 5, 6, 14), captain=7, vice=8, expected_net_points=22,
                )
            positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
            labels = {
                "season": "test", "week": 1,
                "finalized_at": (deadline + timedelta(days=3)).isoformat(),
                "players": [{"player_id": i, "position": pos, "points": 2, "appeared": True}
                            for i, pos in enumerate(positions)],
            }
            outcomes = root / "outcomes.json"
            manifest = root / "audit.json"

            def write_inputs():
                payload = json.dumps(labels).encode()
                outcomes.write_bytes(payload)
                manifest.write_text(json.dumps({"weeks": [{
                    "recommendation": recommendation.name, "recommendation_sha256": digest,
                    "outcomes": outcomes.name, "outcomes_sha256": sha256(payload).hexdigest(),
                }]}))

            def run_report():
                return subprocess.run(
                    [sys.executable, "-m", "fpl_engine", "report", str(manifest),
                     "--as-of", (deadline + timedelta(days=4)).isoformat()],
                    capture_output=True, text=True,
                )

            write_inputs()
            process = run_report()
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads(process.stdout)
            self.assertEqual(result["net_points"], 24)
            self.assertEqual(result["net_points_mae"], 2)
            outcomes.write_bytes(outcomes.read_bytes() + b" ")
            self.assertIn("outcomes digest mismatch", run_report().stderr)
            labels["week"] = 2
            write_inputs()
            self.assertIn("must match the recommendation", run_report().stderr)

    def test_plan_requires_environment_credential(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            config.write_text("{}")
            with patch.dict("os.environ", {"FPL_FEED_TOKEN": ""}):
                process = subprocess.run(
                    [sys.executable, "-m", "fpl_engine", "plan", str(config),
                     str(root / "recommendation.json"), str(root / "captures")],
                    capture_output=True, text=True,
                )
            self.assertEqual(process.returncode, 1)
            self.assertIn("FPL_FEED_TOKEN is required", process.stderr)
            self.assertFalse((root / "recommendation.json").exists())

    def test_near_deadline_protocol_cannot_freeze_early(self):
        from fpl_engine.__main__ import plan

        deadline = datetime.now(timezone.utc) + timedelta(days=10)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            config.write_text(json.dumps({"deadline": deadline.isoformat(),
                                          "provider": "official", "capture_window_hours": 6}))
            with patch("fpl_engine.__main__.OfficialFeed") as feed:
                with self.assertRaisesRegex(ValueError, "Outside the declared"):
                    plan(config, root / "recommendation.json", root / "captures")
                feed.assert_not_called()
