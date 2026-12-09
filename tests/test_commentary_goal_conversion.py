from unittest import TestCase

from research.tools.commentary_goal_conversion import projections


class CommentaryGoalConversionTests(TestCase):
    def test_projection_uses_previous_minutes_and_role_conversion(self):
        rows = [{"player": 1, "role": "Forward", "minutes": 45, "on_target": 1, "goals": 0},
                {"player": 2, "role": "Forward", "minutes": 90, "on_target": 2, "goals": 1}]
        result = projections(rows, 1)
        self.assertGreater(result["shot_conversion"], result["direct_goal_rate"])
        self.assertIsNone(projections(rows, 3))
        self.assertIsNone(projections([rows[0]], 1))
