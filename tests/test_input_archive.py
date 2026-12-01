from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from fpl_engine.input_archive import capture_inputs, read_input_archive
from fpl_engine.snapshots import CaptureEvidence


class InputArchiveTests(unittest.TestCase):
    def test_retains_bound_bytes_once_and_refuses_tampered_raw_source(self):
        now = datetime.now(timezone.utc)
        captures = {}
        for key, fields in {
            "players": {"week": 13, "players": []},
            "fixtures": {"covered_weeks": [13], "fixtures": []},
            "history": {"through_week": 12, "observations": []},
            "raw_event_12": {},
        }.items():
            body = json.dumps({"season": "2026-27", **fields}).encode()
            evidence = CaptureEvidence("test", key, sha256(body).hexdigest(), now, now, "synthetic receipt")
            captures[key] = body, evidence
        deadline = now + timedelta(hours=1)
        with TemporaryDirectory() as directory, patch("fpl_engine.input_archive.OfficialFeed") as provider:
            provider.return_value.capture.return_value = captures
            output = Path(directory) / "source.zip"
            args = dict(season="2026-27", week=13, deadline=deadline)
            receipt = capture_inputs(output, **args)
            provider.assert_called_once_with(5, require_next=True)
            self.assertEqual(receipt["sha256"], sha256(output.read_bytes()).hexdigest())
            with ZipFile(output) as archive:
                self.assertEqual(archive.read("players.json"), captures["players"][0])
                self.assertEqual(json.loads(archive.read("manifest.json"))["deadline"], deadline.isoformat())
            restored, raw = read_input_archive(output, receipt["sha256"])
            self.assertEqual(restored.week, 13)
            self.assertEqual(raw["raw_event_12"], captures["raw_event_12"])
            with self.assertRaisesRegex(ValueError, "archive digest"):
                read_input_archive(output, "0" * 64)
            with self.assertRaises(FileExistsError):
                capture_inputs(output, **args)
            captures["raw_event_12"] = b"changed", captures["raw_event_12"][1]
            rejected = Path(directory) / "rejected.zip"
            with self.assertRaisesRegex(ValueError, "integrity"):
                capture_inputs(rejected, **args)
            self.assertFalse(rejected.exists())
