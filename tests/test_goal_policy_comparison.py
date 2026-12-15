from unittest import TestCase

from fpl_engine.forecast import Player
from research.tools.goal_policy_comparison import common_estimates, cross_score


class GoalPolicyComparisonTests(TestCase):
    def test_all_replacements_use_one_cohort(self):
        players = {i: Player(i, 9, "MID", 50) for i in (1, 2, 3)}
        estimates = {
            1: {"fixture": 5, "recent_goal_component": 0, "direct": .25, "match_first": .3},
            2: {"fixture": 5, "recent_goal_component": None, "direct": .25, "match_first": .3},
            3: {"fixture": 5, "recent_goal_component": 0, "direct": .25},
        }
        result = common_estimates(estimates, {(5, 9): (1.2, 1.5)}, players)
        self.assertEqual(list(result), [1])
        self.assertAlmostEqual(result[1]["venue_opponent"], .2)

    def test_cross_score_retains_hit_and_missing_values(self):
        action = {"xi": (1, 2), "captain": 2, "hit_points": 4}
        self.assertEqual(cross_score(action, {1: 2, 2: 3}), 4)
        self.assertIsNone(cross_score(action, {1: 2, 2: None}))
