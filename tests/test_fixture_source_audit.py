import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fpl_engine.fixture_source_audit import audit


class FixtureSourceAuditTests(unittest.TestCase):
    def test_source_check_normalizes_local_kickoff_and_keeps_score_disagreements(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            week = root / "GW1"
            week.mkdir()
            (week / "fixtures.csv").write_text(
                "match_id,kickoff_time,home_score,away_score\n"
                "25-26-prem-sunderland-vs-arsenal,2025-08-19T15:00:00Z,0,1\n"
            )
            external = root / "external.json"
            row = {"team1": "Sunderland AFC", "team2": "Arsenal FC",
                   "date": "2025-08-19", "time": "16:00", "score": [1, 2]}
            external.write_text(json.dumps({"matches": [row]}))
            result = audit(root, external)
            self.assertEqual(result["paired_fixtures"], 1)
            self.assertEqual(result["archive_only"], [])
            discrepancy, = result["discrepancies"]
            self.assertEqual(discrepancy["archive_kickoff"], discrepancy["external_kickoff"])
            self.assertEqual(discrepancy["archive_score"], [0, 1])
            self.assertEqual(discrepancy["external_score"], [1, 2])
            external.write_text(json.dumps({"matches": [row, row]}))
            with self.assertRaisesRegex(ValueError, "Duplicate independent fixture"):
                audit(root, external)
