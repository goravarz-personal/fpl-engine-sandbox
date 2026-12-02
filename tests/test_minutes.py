import unittest

from fpl_engine.minutes import counts, minutes_forecast


class MinutesTests(unittest.TestCase):
    def test_hurdle_components_account_for_full_mass_and_expected_minutes(self):
        estimate = minutes_forecast([(1, 90), (1, 60), (0, 15), (0, 0)])
        self.assertEqual(estimate.probability_start, 0.5)
        self.assertEqual(estimate.start_minutes, 75)
        self.assertEqual(estimate.probability_substitute_given_not_start, 0.5)
        self.assertEqual(estimate.substitute_minutes, 15)
        self.assertEqual(estimate.probability_sixty, 0.5)
        self.assertEqual(estimate.probability_zero, 0.25)
        self.assertEqual(estimate.expected_minutes, 41.25)

    def test_prior_preserves_states_and_impossible_values_fail(self):
        prior = counts([(1, 90), (0, 0)])
        self.assertEqual(minutes_forecast([], prior=prior, prior_weight=3).expected_minutes, 45)
        self.assertIsNone(minutes_forecast([(1, 90)]).probability_substitute_given_not_start)
        for bad in [(-1, 30), (1, 91), (0, -1), (0, 10.5)]:
            with self.assertRaises(ValueError):
                counts([bad])

    def test_usage_regime_is_defined_only_from_supplied_lag_history(self):
        import pandas as pd
        from research.tools.conditional_minutes import usage_regime

        def classify(starts, minutes):
            return usage_regime(pd.DataFrame({"starts": starts, "minutes": minutes}))

        self.assertEqual(classify([1, 1], [90, 90]), "sparse")
        self.assertEqual(classify([1, 1, 1, 1, 0], [90, 75, 90, 90, 0]), "established")
        self.assertEqual(classify([1, 1, 0, 0, 0], [90, 80, 0, 0, 0]), "rotation")
        self.assertEqual(classify([0, 0, 0], [20, 30, 0]), "substitute")
        self.assertEqual(classify([0, 0, 0], [20, 0, 0]), "rare")
