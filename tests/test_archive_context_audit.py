from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fpl_engine.archive_context_audit import coverage


class ArchivedContextTests(unittest.TestCase):
    def test_counts_unique_league_matches_without_admitting_weather(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            week = root / "season" / "By Gameweek" / "GW1"
            week.mkdir(parents=True)
            (week / "match_enrichment.csv").write_text(
                "match_id,temperature_c,weather_description\n"
                "x-prem-1,0,\nx-prem-1,0,\nx-cup-2,10,rain\n"
            )
            result = coverage(root)
            self.assertIn("unverified", result["classification"])
            weather = result["seasons"]["season"]["match_enrichment.csv"]
            self.assertEqual(weather["league_rows"], 2)
            self.assertEqual(weather["nonempty"]["temperature_c"], {"rows": 2, "matches": 1})
            self.assertEqual(weather["nonempty"]["weather_description"], {"rows": 0, "matches": 0})
