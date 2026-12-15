from unittest import TestCase

from research.tools.decision_quality import points_change, ranked


class DecisionQualityTests(TestCase):
    def test_rank_uses_common_population_and_explicit_tie_break(self):
        self.assertEqual(ranked({1: 6, 2: 6, 3: 20}, {2, 1}), {1: 1, 2: 2})

    def test_transfer_opportunity_cost_includes_sales_and_unknowns(self):
        self.assertEqual(points_change((85, 344), (52, 31), {85: 2, 344: 0, 52: 6, 31: 3}), -7)
        self.assertIsNone(points_change((85,), (31,), {85: 2}))
