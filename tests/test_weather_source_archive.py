from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from fpl_engine.providers import weather_row
from research.tools.capture_fixture_weather import verified_ground


class WeatherSourceArchiveTests(unittest.TestCase):
    def test_rebind_weather_to_receipted_fixture_and_ground(self):
        root = Path(__file__).resolve().parents[1] / "research/sources/official/weather"
        source = root / "gw15-early-captures.zip"
        summary = json.loads((root / "gw15-early-evidence.json").read_bytes())
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), summary["sha256"])
        with ZipFile(source) as archive:
            manifest = json.loads(archive.read("evidence.json"))
            coordinate_bytes = (root.parents[1] / "observed-venue-coordinates.json").read_bytes()
            self.assertEqual(sha256(coordinate_bytes).hexdigest(), manifest["coordinates_sha256"])
            registry = json.loads(coordinate_bytes)
            deadline = datetime.fromisoformat(manifest["deadline"])
            bootstrap = json.loads(archive.read("bootstrap.json"))
            fixtures = {r["id"]: r for r in json.loads(archive.read("fixtures.json"))}
            for name, receipt in manifest["receipts"].items():
                self.assertEqual(sha256(archive.read(f"{name}.json")).hexdigest(), receipt["sha256"])
                self.assertLess(datetime.fromisoformat(receipt["received_at"]), deadline)
            self.assertEqual(len(manifest["weather"]), 10)
            for row in manifest["weather"]:
                identifier = row["fixture_id"]
                with self.subTest(fixture=identifier):
                    fixture = fixtures[identifier]
                    self.assertEqual(fixture["event"], 15)
                    ground = json.loads(archive.read(f"fixture-{identifier}-ground.json"))
                    self.assertEqual(verified_ground(bootstrap, fixture, ground), row["ground"])
                    coord = registry["venues"][row["ground"]]
                    self.assertEqual(coord["source_sha256"], row["coordinate_receipt"]["sha256"])
                    self.assertLess(datetime.fromisoformat(row["coordinate_receipt"]["received_at"]), deadline)
                    payload = json.loads(archive.read(f"fixture-{identifier}-weather.json"))
                    received = manifest["receipts"][f"fixture-{identifier}-weather"]["received_at"]
                    result = weather_row(payload, identifier, datetime.fromisoformat(fixture["kickoff_time"]), received)
                    self.assertEqual(result, {k: row[k] for k in result})
