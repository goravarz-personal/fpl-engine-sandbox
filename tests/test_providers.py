from datetime import datetime, timezone
from pathlib import Path
import json
import unittest
from zipfile import ZipFile

from fpl_engine.context_inputs import load_context
from fpl_engine.providers import normalize_match, weather_row
from fpl_engine.snapshots import CaptureEvidence


class ProviderTests(unittest.TestCase):
    def test_real_structured_fixture_joins_by_provider_codes_and_receive_time(self):
        root = Path(__file__).resolve().parents[1]
        directory = root / "experiments/context/2026-27-gw12-ars-mci"
        evidence = json.loads((directory / "evidence.json").read_bytes())
        received = datetime.fromisoformat(evidence["available_at"])
        context = load_context(
            (directory / "context.json").read_bytes(),
            CaptureEvidence("official structured PL", "2645305", evidence["context_sha256"],
                            received, received, "retained HTTPS receipt"),
            season="2026-27", deadline=datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc),
        )
        with ZipFile(root / "experiments/prospective/2026-27-gw14/captures.zip") as archive:
            bootstrap = json.loads(archive.read("raw_bootstrap.json"))
            fixtures = json.loads(archive.read("raw_fixtures.json"))
            event = json.loads(archive.read("raw_event_12.json"))
        fixture = next(row for row in fixtures if row["id"] == 111)
        data = {name: json.loads((directory / f"{name}.json").read_bytes())
                for name in ("match", "lineups", "events")}
        result = normalize_match(bootstrap, fixture, event, data, received)
        self.assertEqual(result, json.loads((directory / "context.json").read_bytes())["reports"])
        self.assertEqual(context.reports[0].formation, "4-2-3-1")
        self.assertEqual(context.reports[0].manager, "51018")
        self.assertEqual(len(context.reports), 2)

    def test_weather_uses_exact_utc_hour_and_valid_units(self):
        kickoff = datetime(2026, 12, 1, 18, 45, tzinfo=timezone.utc)
        data = {
            "utc_offset_seconds": 0,
            "hourly_units": {"temperature_2m": "°C", "wind_speed_10m": "km/h"},
            "hourly": {"time": ["2026-12-01T17:00", "2026-12-01T18:00"],
                       "temperature_2m": [2, 5], "wind_speed_10m": [10, 13]},
        }
        self.assertEqual(weather_row(data, 12, kickoff, "receipt")["temperature_c"], 5)
        data["hourly"]["wind_speed_10m"][1] = None
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            weather_row(data, 12, kickoff, "receipt")
