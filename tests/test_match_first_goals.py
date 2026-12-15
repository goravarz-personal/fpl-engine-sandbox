import unittest

from fpl_engine.forecast import Fixture
from research.tools.match_first_goals import allocate_goals, team_rates


class MatchFirstGoalsTests(unittest.TestCase):
    def test_sparse_lineup_does_not_receive_every_team_goal(self):
        allocations = allocate_goals(2, {3: (90, .02), 7: (45, .01)})
        self.assertAlmostEqual(sum(allocations.values()), 2 * 135 / 990)
        self.assertAlmostEqual(allocations[3], 4 * allocations[7])
        self.assertEqual(allocate_goals(2, {3: (90, 0.)}), {})

    def test_team_rates_use_opposing_venue_and_shrink_unseen_clubs(self):
        past = {1: Fixture(1, 1, 1, 2), 2: Fixture(2, 2, 2, 1)}
        known = {1: (4, 0), 2: (0, 2)}
        later = (Fixture(3, 3, 2, 1), Fixture(4, 3, 3, 4))
        history = team_rates(past, known, later)
        self.assertLess(history[3, 2][0], history[3, 2][1])
        self.assertGreater(history[3, 1][0], history[3, 1][1])
        self.assertEqual(history[4, 3], (2., 2.))

    def test_rejects_target_score_even_if_identity_is_known(self):
        target = Fixture(1, 3, 1, 2)
        with self.assertRaisesRegex(ValueError, "precede"):
            team_rates({1: target}, {1: (4, 1)}, (target,))
