import unittest

from research.tools.capture_fixture_weather import verified_ground


class FixtureWeatherTests(unittest.TestCase):
    def test_prospective_ground_requires_same_fixture_clock_and_clubs(self):
        bootstrap = {"teams": [{"id": 1, "code": 10}, {"id": 2, "code": 20}]}
        fixture = {"code": 32, "kickoff_time": "2026-12-05T15:00:00Z", "team_h": 1, "team_a": 2}
        summary = {"matchId": 32, "kickoff": "2026-12-05T15:00:00",
                   "kickoffTimezoneString": "Europe/London", "homeTeam": {"id": "10"},
                   "awayTeam": {"id": "20"}, "ground": "Reserve Ground"}
        self.assertEqual(verified_ground(bootstrap, fixture, summary), "Reserve Ground")
        with self.assertRaisesRegex(ValueError, "does not agree"):
            verified_ground(bootstrap, fixture, summary | {"homeTeam": {"id": "20"}})

    def test_retained_prospective_batch_binds_receipts_and_forecast_context(self):
        from datetime import datetime
        from hashlib import sha256
        import json
        from pathlib import Path
        from zipfile import ZipFile

        from fpl_engine.context_inputs import load_context
        from fpl_engine.snapshots import CaptureEvidence

        root = Path(__file__).resolve().parents[1] / "research/sources/official/weather"
        evidence = json.loads((root / "gw14-evidence.json").read_bytes())
        archive = root / "gw14-captures.zip"
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(), evidence["sha256"])
        self.assertEqual(len(evidence["fixtures"]), 10)
        with ZipFile(archive) as package:
            for row in evidence["fixtures"]:
                prefix = str(row["fixture_id"])
                def read(name):
                    return package.read(f"{prefix}/{name}.json")
                ground = json.loads(read("ground-evidence"))
                receipt = json.loads(read("evidence"))
                for name, digest in (
                    ("ground", ground["fixture_receipt"]["sha256"]),
                    ("venue", ground["venue_sha256"]),
                    ("weather", receipt["receipts"]["weather"]["sha256"]),
                ):
                    self.assertEqual(sha256(read(name)).hexdigest(), digest)
                received = datetime.fromisoformat(receipt["available_at"])
                context = load_context(read("context"), CaptureEvidence(
                    receipt["receipts"]["weather"]["source"], "retained", receipt["context_sha256"],
                    received, received, "retained official archive receipt"),
                    season="2026-27", deadline=datetime.fromisoformat(ground["forecast_deadline"]))
                self.assertEqual(context.weather[0].fixture_id, row["fixture_id"])
                self.assertEqual(context.weather[0].available_at, received)
                self.assertIsNone(context.weather[0].issued_at)
