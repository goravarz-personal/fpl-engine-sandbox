import unittest

from research.tools.component_form_replay import components


class ComponentReplayTests(unittest.TestCase):
    def test_old_xa_changes_only_assist_adjustment_and_combined_arm(self):
        match = {"minutes": 90, "total_points": 2, "position": "MID", "goals_scored": 0,
                 "expected_goals": 0, "expected_assists": 0, "assists": 0}
        history = {week: [dict(match)] for week in range(1, 8)}
        original = components(history)
        history[1][0]["expected_assists"] = 1
        adjusted = components(history)
        self.assertEqual(adjusted["recent_five"], original["recent_five"])
        self.assertEqual(adjusted["xg_only"], original["xg_only"])
        self.assertEqual(adjusted["minutes_only"], original["minutes_only"])
        self.assertGreater(adjusted["xa_only"], original["xa_only"])
        self.assertEqual(adjusted["combined"], adjusted["xa_only"])
        del history[1][0]["expected_assists"]
        self.assertEqual(components(history), original)
