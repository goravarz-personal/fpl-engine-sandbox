from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fpl_engine.official import OfficialFeed
from ops.gw15_manual import prepare, verify_published


class ManualGW15Tests(unittest.TestCase):
    def test_outside_window_and_existing_ledger_do_not_start_capture(self):
        t = datetime(2026, 12, 12, 13, 30, tzinfo=timezone.utc)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            stage, ledger = root / "stage", root / "ledger"
            with patch("ops.gw15_manual.datetime", wraps=datetime) as clock, \
                 patch("ops.gw15_manual.run_locked") as launch, \
                 patch("ops.gw15_manual.verify_published") as verify:
                clock.now.return_value = t - timedelta(hours=6, microseconds=1)
                self.assertEqual(prepare(ledger, stage), "outside_window")
                clock.now.return_value = t
                self.assertEqual(prepare(ledger, stage), "missed_window")
                (ledger / "trials/gw15").mkdir(parents=True)
                self.assertEqual(prepare(ledger, stage), "already_retained")
                verify.assert_called_once_with(ledger)
                launch.assert_not_called()
                self.assertFalse(stage.exists())

    def test_changed_deadline_stops_public_feed_before_fixture_fetch(self):
        t = datetime(2026, 12, 12, 13, 30, tzinfo=timezone.utc)
        bootstrap = json.dumps({"events": [
            {"id": 1, "deadline_time": "2026-08-15T11:00:00+00:00"},
            {"id": 15, "deadline_time": "2026-12-12T14:30:00+00:00", "is_next": True},
        ]}).encode()
        with patch("fpl_engine.official.datetime", wraps=datetime) as clock, \
             patch("fpl_engine.official.read_public", return_value=(
                 bootstrap, type("Receipt", (), {"available_at": t - timedelta(hours=1)})(),
             )) as read:
            clock.now.return_value = t - timedelta(hours=1)
            with self.assertRaisesRegex(ValueError, "does not match the official"):
                OfficialFeed(require_next=True).capture("2026-27", 15, t)
            self.assertEqual(read.call_count, 1)

    def test_local_seal_alone_is_insufficient_to_claim_publication(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            trial = root / "trials/gw15"
            trial.mkdir(parents=True)
            (trial / "run.json").write_text("{}")
            with patch("ops.gw15_manual.verify_public"):
                with self.assertRaisesRegex(ValueError, "no independent"):
                    verify_published(root)

    def test_pinned_plan_runs_from_archived_inputs_and_synthetic_clocks(self):
        import subprocess
        import sys

        from ops.gw15_locked import restore
        from ops.gw15_manual import verify_public

        source = Path(__file__).resolve().parents[1] / "research/sources/official/2026-27-gw14-2026-12-02.zip"
        script = """
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import fpl_engine.__main__ as cli
from fpl_engine.snapshots import CaptureEvidence
from ops.run_guarded_plan import guarded_plan

now = datetime(2026, 12, 12, 8, tzinfo=timezone.utc)
with ZipFile(sys.argv[1]) as archive:
    bootstrap = json.loads(archive.read("raw_bootstrap.json"))
    for row in bootstrap["events"]:
        row["is_next"] = row["id"] == 15
    reviewed = json.loads(Path(sys.argv[2]).read_bytes())
    owned = dict(reviewed["squad"]["purchase_prices"])
    bootstrap["elements"] = [row for row in bootstrap["elements"] if row["id"] in owned]
    def fixture(client, endpoint):
        if endpoint == "bootstrap-static/":
            body = json.dumps(bootstrap).encode()
        elif endpoint == "fixtures/":
            body = archive.read("raw_fixtures.json")
        else:
            _, week, _ = endpoint.strip("/").split("/")
            body = archive.read(f"raw_event_{week}.json")
        digest = sha256(body).hexdigest()
        return body, CaptureEvidence(
            "https://fantasy.premierleague.com/api/" + endpoint,
            digest, digest, now, now, "SYNTHETIC OFFLINE REHEARSAL",
        )
    with patch.object(cli, "datetime", wraps=datetime) as cli_clock, \\
         patch("fpl_engine.official.datetime", wraps=datetime) as official_clock, \\
         patch("fpl_engine.weekly.datetime", wraps=datetime) as freeze_clock, \\
         patch("fpl_engine.official.read_public", side_effect=fixture):
        for clock in (cli_clock, official_clock, freeze_clock):
            clock.now.return_value = now
        result = guarded_plan(Path(sys.argv[2]), Path(sys.argv[3]), paired=True)
        assert result["status"] == "created"
"""
        with TemporaryDirectory(prefix="gw15-synthetic-only-") as directory:
            root = Path(directory)
            config = restore(root)
            trial = root / "synthetic" / "trials" / "gw15"
            def launch(destination):
                subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.');" + script,
                                str(source), str(config), str(destination)], cwd=root, check=True, timeout=100)

            with patch("ops.gw15_manual.datetime", wraps=datetime) as clock, \
                 patch("ops.gw15_manual.run_locked", side_effect=launch):
                clock.now.return_value = datetime(2026, 12, 12, 8, tzinfo=timezone.utc)
                self.assertEqual(prepare(root / "unused-ledger", root / "synthetic"), "ready_to_anchor")
            self.assertFalse((trial.parent / ".gw15.lock").exists())
            verify_public(trial)
            with self.assertRaisesRegex(ValueError, "no independent"):
                verify_published(root / "synthetic")

            from hashlib import sha256
            from zipfile import ZipFile
            from ops.evidence_packet import attest, pack

            stage = root / "synthetic"
            packet, delivery, metadata = (root / name for name in
                                          ("evidence-packet.zip", "delivery.zip", "provider.http"))
            pack(stage, packet)
            with ZipFile(delivery, "x") as archive:
                archive.write(packet, packet.name)
            metadata.write_text("HTTP/2 200 OK\nDate: Sat, 12 Dec 2026 08:01:01 GMT\n\n" + json.dumps({
                "id": 0, "workflow_run": {"id": 0, "repository_id": 1480978469},
                "name": "fpl-public-evidence-0-1", "created_at": "2026-12-12T08:01:00+00:00",
                "digest": "sha256:" + sha256(delivery.read_bytes()).hexdigest(),
            }))
            attest(packet, delivery, metadata, "0", "1480978469", "1", stage)
            self.assertEqual(verify_published(stage)["artifact_id"], 0)
