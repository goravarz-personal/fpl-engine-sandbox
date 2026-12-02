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

    def test_scheduler_respects_window_and_reuses_existing_origin(self):
        from fpl_engine.input_archive import capture_next_inputs

        now = datetime.now(timezone.utc)
        deadline = now + timedelta(hours=2)
        events = [
            {"id": 1, "deadline_time": deadline.replace(month=8, day=15).isoformat(),
             "is_next": False, "finished": True, "data_checked": True},
            {"id": 13, "deadline_time": deadline.isoformat(), "is_next": True,
             "finished": False, "data_checked": False},
        ]
        with TemporaryDirectory() as directory, patch("fpl_engine.official.read_public") as get, \
             patch("fpl_engine.input_archive.capture_inputs") as capture, \
             patch("fpl_engine.input_archive.read_input_archive") as restore:
            root = Path(directory)
            get.return_value = json.dumps({"events": events}).encode(), None
            skip = capture_next_inputs(root, window_hours=1)
            self.assertEqual(skip["status"], "outside_window")
            capture.assert_not_called()

            def write(path, **kwargs):
                path.write_bytes(b"bundle")
                return {"path": str(path), "sha256": sha256(b"bundle").hexdigest(), "receipts": 3}

            capture.side_effect = write
            first = capture_next_inputs(root)
            self.assertEqual(first["status"], "captured")
            self.assertEqual(capture.call_args.kwargs["deadline"], deadline)
            capture.side_effect = FileExistsError()
            restore.return_value = type("Snapshot", (), {
                "season": capture.call_args.kwargs["season"], "week": 13, "deadline": deadline,
            })(), {"players": None, "fixtures": None, "history": None}
            repeat = capture_next_inputs(root)
            self.assertEqual(repeat, first | {"status": "already_captured"})
