from unittest import TestCase

from research.tools.commentary_shot_share import replay


class CommentaryShotShareTests(TestCase):
    def test_same_round_shots_and_target_role_do_not_enter_prior(self):
        outputs = replay({8: [(1, "Forward", .5), (2, "Forward", .2)],
                          9: [(1, "Midfielder", .3), (3, "Forward", .9)]})
        self.assertEqual(outputs[8]["by_previous_position"], {})
        result = outputs[9]["by_previous_position"]
        self.assertNotIn("Midfielder", result)
        self.assertEqual(result["all"]["n"], 1)
        self.assertAlmostEqual(result["Forward"]["role_prior_mae"], .1)
        self.assertAlmostEqual(result["Forward"]["own_recent_mae"], .2)
        self.assertAlmostEqual(result["Forward"]["shrunk_mae"], .025)
