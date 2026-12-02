import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from hashlib import sha256

from ops.evidence_packet import append, attest, pack, verify_recovery
from ops.hosted_cycle import changes_only, run


class HostedCycleTests(unittest.TestCase):
    def setUp(self):
        self.original = (Path(__file__).resolve().parents[1]
                         / "experiments/prospective/2026-27-gw13-matched-prior3")

    def test_archived_publication_timestamp_conflict_and_independent_restore(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            delta, ledger = root / "delta", root / "ledger"
            trial = delta / "trials/gw13"
            copytree(self.original, trial)
            ledger.mkdir()
            packet, delivery, meta = (root / name for name in
                                      ("evidence-packet.zip", "delivery.zip", "meta.json"))
            pack(delta, packet)
            with ZipFile(delivery, "x") as archive:
                archive.write(packet, packet.name)
            frozen = json.loads((trial / "recommendation.json").read_bytes())
            data = {"id": 5, "name": "fpl-public-evidence-7-1",
                    "workflow_run": {"id": 7, "repository_id": 8},
                    "digest": "sha256:" + sha256(delivery.read_bytes()).hexdigest(),
                    "created_at": frozen["deadline"]}
            def metadata(date):
                meta.write_text(f"HTTP/2.0 200 OK\r\nDate: {date}\r\n\r\n" + json.dumps(data))

            metadata("Tue, 01 Dec 2026 18:30:00 GMT")
            args = (packet, delivery, meta, "7", "8", "1", delta)
            with self.assertRaisesRegex(ValueError, "outside"):
                attest(*args)
            data["created_at"] = "2026-12-01T16:00:00+00:00"
            with self.assertRaisesRegex(ValueError, "outside"):
                attest(*args)
            metadata("Tue, 01 Dec 2026 16:00:30 GMT")
            attest(*args)
            append(delta, ledger)
            append(delta, ledger)
            self.assertEqual((ledger / "trials/gw13/recommendation.json").read_bytes(),
                             (self.original / "recommendation.json").read_bytes())
            self.assertEqual((ledger / "attestations/7-1-delivery.zip").read_bytes(), delivery.read_bytes())
            self.assertEqual(verify_recovery(ledger, "7", "1", "8")["artifact_id"], 5)
            recovered = ledger / "trials/gw13/recommendation.json"
            recovered.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                verify_recovery(ledger, "7", "1", "8")
            recovered.write_bytes((self.original / "recommendation.json").read_bytes())
            (trial / "recommendation.json").write_bytes(b"conflict")
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                append(delta, ledger)

    def test_pending_and_missed_window_do_not_create_forecast_or_block_settlement(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            ledger, staging, delta = (root / name for name in ("ledger", "staging", "delta"))
            ledger.mkdir()
            with patch("ops.hosted_cycle.capture_next_inputs", return_value={"status": "outside_window"}), \
                 patch("ops.hosted_cycle.settle_archives", return_value={"archives": {}, "errors": 0}) as settle, \
                 patch("ops.hosted_cycle.datetime") as clock, patch("ops.hosted_cycle.run_locked") as plan:
                clock.now.return_value = datetime(2026, 12, 13, tzinfo=timezone.utc)
                result = run(ledger, staging, trial="gw15")
                self.assertIn({"trial": "gw15", "status": "missed_window"}, result["capture_and_plan"])
                self.assertEqual(settle.call_count, 2)
                plan.assert_not_called()
            changes_only(staging, ledger, delta)
            self.assertEqual(list(delta.iterdir()), [])

    def test_gw15_exact_utc_boundary_and_late_start(self):
        starts = datetime(2026, 12, 12, 7, 30, tzinfo=timezone.utc)
        ends = starts + timedelta(hours=6)
        epsilon = timedelta(microseconds=1)
        cases = ((starts - epsilon, "outside_window"), (starts, "pinned"),
                 (ends - epsilon, "pinned"), (ends, "missed_window"),
                 (ends + epsilon, "missed_window"))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("ops.hosted_cycle.capture_next_inputs", return_value={}), \
                 patch("ops.hosted_cycle.settle_archives", return_value={}), \
                 patch("ops.hosted_cycle.datetime") as clock, \
                 patch("ops.hosted_cycle.run_locked", return_value={"status": "pinned"}) as plan:
                for index, (when, status) in enumerate(cases):
                    with self.subTest(when=when):
                        plan.reset_mock()
                        clock.now.return_value = when
                        result = run(root / "ledger", root / str(index), trial="gw15")
                        self.assertEqual(result["capture_and_plan"][-1]["status"], status)
                        self.assertEqual(plan.called, status == "pinned")

    def test_ownership_packet_requires_predeadline_provider_anchor(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            stage = root / "stage"
            trial = stage / "ownership/midfield"
            trial.mkdir(parents=True)
            (trial / "registration.json").write_text(json.dumps({
                "registered_at": "2027-01-01T07:00:00+00:00",
                "first_deadline": "2027-01-01T12:00:00+00:00",
            }))
            packet, delivery, metadata = (root / name for name in
                                          ("evidence-packet.zip", "delivery.zip", "meta.http"))
            pack(stage, packet)
            with ZipFile(delivery, "x") as archive:
                archive.write(packet, packet.name)
            data = {"id": 5, "name": "fpl-public-evidence-7-1",
                    "workflow_run": {"id": 7, "repository_id": 8},
                    "digest": "sha256:" + sha256(delivery.read_bytes()).hexdigest(),
                    "created_at": "2027-01-01T10:00:00+00:00"}
            for hour in (12, 11):
                metadata.write_text(f"HTTP/2 200 OK\nDate: Fri, 01 Jan 2027 {hour}:00:00 GMT\n\n"
                                    + json.dumps(data))
                if hour == 12:
                    with self.assertRaisesRegex(ValueError, "outside the ownership"):
                        attest(packet, delivery, metadata, "7", "8", "1", stage)
                else:
                    attest(packet, delivery, metadata, "7", "8", "1", stage)
                    self.assertEqual(verify_recovery(stage, "7", "1", "8")["artifact_id"], 5)
