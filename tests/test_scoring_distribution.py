import unittest

from research.tools.scoring_distribution import indicators, probability


class ScoringDistributionTests(unittest.TestCase):
    def test_nested_scoring_tails_and_missing_components(self):
        rows = [indicators(0, 0, {}), indicators(60, 7, {"clean_sheets": 1}),
                indicators(90, 15, {"goals_scored": 1, "assists": 0})]
        result = probability(rows, rows[-1:])
        for values in result.values():
            probabilities = [values[f"points_{n}"] for n in (5, 7, 10, 15)]
            self.assertEqual(probabilities, sorted(probabilities, reverse=True))
            self.assertLessEqual(values["sixty_minutes"], values["positive_minutes"])
        self.assertNotIn("clean_sheet_credit", rows[0])
        self.assertEqual(result["position"]["clean_sheet_credit"], 1.0)
