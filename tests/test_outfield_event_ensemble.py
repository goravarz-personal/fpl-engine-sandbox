import unittest

from research.tools.outfield_event_ensemble import events, metrics, predict


class OutfieldEventEnsembleTests(unittest.TestCase):
    def test_missing_event_does_not_become_a_negative_and_keeps_matched_support(self):
        cases = [(0, None, events(0, {})), (2, False, events(10, {"goals_scored": 1})),
                 (2, True, events(2, {"goals_scored": 0}))]
        probabilities = predict(cases, cases[-1:], True)
        self.assertEqual(probabilities["position"]["goal"], .5)
        self.assertNotIn("assist", probabilities["ensemble"])
        self.assertLess(probabilities["recent"]["goal"], .5)
        self.assertLess(probabilities["ensemble"]["goal"], .5)
        components = [probabilities[m]["goal"] for m in ("recent", "venue", "minutes_hurdle")]
        self.assertAlmostEqual(probabilities["ensemble"]["goal"], sum(components) / 3)
        self.assertEqual(set(probabilities["position"]), set(probabilities["ensemble"]))

    def test_empirical_calibration_and_hit_count(self):
        report = metrics([(10, .8, True), (12, .2, False)])
        self.assertAlmostEqual(report["brier"], .04)
        self.assertEqual(report["top_20_hits"], 1)
        self.assertEqual([b["observed"] for b in report["calibration"]], [0, 1])
