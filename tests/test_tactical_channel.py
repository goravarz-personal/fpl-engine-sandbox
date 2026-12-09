import unittest

from research.tools.tactical_channel import fit_channel


class TacticalChannelTests(unittest.TestCase):
    def test_sparse_and_invariant_history_fall_back(self):
        self.assertIsNone(fit_channel([(50, 2)] * 99))
        invariant = fit_channel([(50, 2)] * 100)
        self.assertEqual(invariant.adjust(3, 60), 3)

    def test_fit_adjusts_only_supported_attacking_component(self):
        fit = fit_channel([(40, -1), (60, 1)] * 50)
        self.assertAlmostEqual(fit.coefficient, 100 / 110)
        self.assertEqual(fit.adjust(3, None), 3)
        self.assertEqual(fit.adjust(0.25, 40), 0)
        self.assertGreater(fit.adjust(3, 60), 3)
        with self.assertRaises(ValueError):
            fit.adjust(3, 120)
