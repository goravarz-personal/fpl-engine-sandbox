from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fpl_engine.monitoring import FinalizedAudit, performance_report
from fpl_engine.scoring import Outcome
from fpl_engine.weekly import audit_recommendation, freeze_recommendation


class WeeklyTests(unittest.TestCase):
    def test_freezes_once_and_audits_only_after_deadline_with_digest(self):
        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        with TemporaryDirectory() as directory, patch("fpl_engine.weekly.datetime") as clock:
            clock.now.return_value = deadline - timedelta(hours=1)
            clock.fromisoformat.side_effect = datetime.fromisoformat
            path = Path(directory) / "gw.json"
            arguments = {
                "season": "test", "week": 1, "deadline": deadline, "model_revision": "test",
                "input_digests": ("0" * 64,), "starters": (0, 2, 3, 4, 7, 8, 9, 10, 11, 12, 13),
                "bench": (1, 5, 6, 14), "captain": 7, "vice": 8,
                "expected_net_points": 21,
            }
            digest = freeze_recommendation(path, **arguments)
            with self.assertRaises(FileExistsError):
                freeze_recommendation(path, **arguments)
            positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
            outcomes = {i: Outcome(pos, 2, True) for i, pos in enumerate(positions)}
            with self.assertRaisesRegex(ValueError, "elapsed deadline"):
                audit_recommendation(path, digest, outcomes)
            clock.now.return_value = deadline + timedelta(days=1)
            self.assertEqual(audit_recommendation(path, digest, outcomes).points, 24)
            finalized = deadline + timedelta(hours=8)
            entries = (FinalizedAudit(path, digest, finalized, outcomes),)
            self.assertEqual(performance_report(entries, finalized)["scored_weeks"], 0)
            report = performance_report(entries, deadline + timedelta(days=1))
            self.assertEqual(report["net_points"], 24)
            self.assertEqual(report["net_points_mae"], 3)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                performance_report(entries * 2, deadline + timedelta(days=1))
            with self.assertRaisesRegex(ValueError, "deadline has passed"):
                freeze_recommendation(Path(directory) / "late.json", **arguments)
            path.write_text("edited")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                audit_recommendation(path, digest, outcomes)
