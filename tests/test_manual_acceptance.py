from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fpl_engine.official import API
from fpl_engine.snapshots import CaptureEvidence
from ops.manual_acceptance import capture


class ManualAcceptanceTests(unittest.TestCase):
    def test_capture_retains_only_public_raw_sources(self):
        now = datetime.now(timezone.utc)
        payloads = {"bootstrap-static/": b'{"events":[],"elements":[],"teams":[]}',
                    "fixtures/": b'[{"id":1}]'}

        def read(_, endpoint):
            body = payloads[endpoint]
            digest = sha256(body).hexdigest()
            return body, CaptureEvidence(API + endpoint, digest, digest, now, now, "test")

        with TemporaryDirectory() as directory:
            stage = Path(directory)
            with patch("ops.manual_acceptance.read_public", side_effect=read) as source:
                capture(stage, "100", "1")
                self.assertEqual(source.call_count, 2)
            root = stage / "acceptance/100-1"
            self.assertEqual({p.name for p in root.iterdir()}, {"bootstrap.json", "fixtures.json", "receipts.json"})
            for kind, receipt in json.loads((root / "receipts.json").read_bytes()).items():
                self.assertEqual(sha256((root / f"{kind}.json").read_bytes()).hexdigest(), receipt["sha256"])

    def test_workflow_has_only_manual_dispatch_and_fixed_destination(self):
        workflow = Path(__file__).resolve().parents[1] / "ops/manual-acceptance.workflow.example.yml"
        text = workflow.read_text()
        trigger = text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertEqual([line for line in trigger.splitlines() if line.startswith("  ")
                          and not line.startswith("    ")], ["  workflow_dispatch:"])
        self.assertIn("environment: fpl-evidence-publication", text)
        self.assertIn("repository: goravarz-personal/fpl-engine-evidence", text)
        self.assertIn("ref: main", text)
