import unittest

from research.tools.outfield_decision_sensitivity import complete_week


class ScoredOutfieldTests(unittest.TestCase):
    def test_double_requires_both_fixture_ids_and_supported_values(self):
        a = {"fixture_id": 1, "total_points": 2.5}
        b = {"fixture_id": 2, "total_points": 3}
        self.assertEqual(complete_week([], set()), 0)
        self.assertEqual(complete_week([a, b], {1, 2}), 5.5)
        self.assertIsNone(complete_week([a], {1, 2}))
        self.assertIsNone(complete_week([a, {"fixture_id": 2}], {1, 2}))
        self.assertIsNone(complete_week([a, a], {1, 2}))
