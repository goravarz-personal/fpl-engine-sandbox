from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.usage_inputs import UsageLabel
from research.tools.appearance_eligibility import audit
from research.tools.captain_dependence import fallback_bounds


class AppearanceEvidenceTests(unittest.TestCase):
    def test_overlap_does_not_make_old_labels_temporally_eligible(self):
        t = datetime(2026, 12, 1, tzinfo=timezone.utc)
        a = UsageLabel(1, 10, 10, 1, 90, 8, t)
        b = UsageLabel(2, 11, 11, 0, 0, 0, t)
        report = audit(((a, b), (b,)), {10: t-timedelta(days=10), 11: t-timedelta(days=4)})
        self.assertEqual(report["raw_cohort_sizes"], [2, 1])
        self.assertEqual(report["common_keys"], 1)
        self.assertEqual(report["distinct_keys"], 2)
        self.assertEqual(report["earlier_rounds"][1]["earlier_labels_available_before_deadline"], 0)

    def test_fallback_coupling_bounds_include_fractional_mass_and_negatives(self):
        self.assertEqual(fallback_bounds(.375, [-4, 0, 5, 10]), (-1.0, 3.125))
        self.assertEqual(fallback_bounds(0, [1, 2]), (0, 0))
        self.assertEqual(fallback_bounds(1, [1, 3]), (2, 2))
        with self.assertRaises(ValueError):
            fallback_bounds(1.1, [1, 3])
