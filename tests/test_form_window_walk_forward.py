import unittest

from research.tools.form_window_walk_forward import fit, vector


class FormWindowWalkForwardTests(unittest.TestCase):
    def test_form_windows_keep_short_history_explicit(self):
        history = {1: [{"total_points": 0}], 2: [{"total_points": 2}], 3: [{"total_points": 7}]}
        self.assertEqual(vector(history), (7, 3, None, None, None))

    def test_earlier_training_fit_is_a_convex_mixture(self):
        with self.assertRaisesRegex(ValueError, "earlier eligible"):
            fit([])
        weights = fit([((1, 3, 3, 3, 3), 1), ((2, 4, 4, 4, 4), 2)])
        self.assertAlmostEqual(sum(weights), 1)
        self.assertGreater(weights[0], .99)
