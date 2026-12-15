import unittest

from research.tools.high_return_metrics import rank_metrics
from research.tools.outfield_scale_audit import FIELDS, component_delta


class ScaleAndRankTests(unittest.TestCase):
    def test_reconciliation_rejects_an_unaccounted_residual(self):
        observed = dict.fromkeys(FIELDS, 0)
        projected = observed | {"appearance_points": 1, "total_points": 1}
        self.assertEqual(sum(component_delta(observed, projected, 0).values()), 1)
        with self.assertRaisesRegex(ValueError, "reconcile"):
            component_delta(observed, projected | {"total_points": 2}, 0)

    def test_common_rank_mask_and_captain_row(self):
        vectors = {"a": {1: 6, 2: 5, 3: 10}, "b": {1: 4, 2: 9, 3: None}}
        result = rank_metrics(vectors, {1: 7, 2: 10, 3: 10}, {1: "MID", 2: "MID", 3: "MID"},
                              {1: 60, 2: 90, 3: 0}, top=1)
        self.assertEqual(result["common_observations"], 2)
        self.assertEqual(result["groups"]["MID"]["a"]["high_return"]["10"]["hits"], 0)
        self.assertEqual(result["groups"]["outfield"]["b"]["captain_actual_points"], 10)
        self.assertEqual(rank_metrics(vectors, {}, {}, {})["status"], "no_eligible_outcomes")
