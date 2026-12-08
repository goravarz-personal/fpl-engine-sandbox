import unittest

from research.tools.historical_context_readiness import run


class HistoricalContextReadinessTests(unittest.TestCase):
    def test_twelve_checked_rounds_match_the_official_calendar_without_a_forecast(self):
        report = run()
        self.assertEqual(report["week"], 15)
        self.assertEqual(report["match_sheets_by_week"], dict.fromkeys(range(3, 15), 10))
        self.assertEqual(report["shot_receipts_by_week"], report["match_sheets_by_week"])
        self.assertEqual(report["venue_profiles"], 40)
        self.assertEqual(report["supported_matching_venue_metrics"]["shots_on_target"], 10)
