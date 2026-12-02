import unittest

from fpl_engine.scoring import Outcome, choose_captains, settle


class ScoringTests(unittest.TestCase):
    def setUp(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        self.outcomes = {i: Outcome(pos, 2, True) for i, pos in enumerate(positions)}
        self.xi = (0, 2, 3, 4, 7, 8, 9, 10, 11, 12, 13)
        self.bench = (1, 14, 5, 6)

    def test_autosubs_respect_formation_and_captain_falls_back(self):
        for p in (0, 2, 7):
            self.outcomes[p] = Outcome(self.outcomes[p].position, 0, False)
        self.outcomes[14] = Outcome("FWD", 6, True)
        self.outcomes[5] = Outcome("DEF", 4, True)
        self.outcomes[8] = Outcome("MID", 3, True)
        score = settle(self.xi, self.bench, 7, 8, self.outcomes, hit_points=4)
        self.assertEqual(set(score.lineup).intersection(self.bench), {1, 14, 5})
        self.assertEqual(score.bonus_player, 8)
        self.assertEqual(score.points, 28)

    def test_card_or_appearance_keeps_captain_even_at_zero_points(self):
        self.outcomes[7] = Outcome("MID", 0, True)
        score = settle(self.xi, self.bench, 7, 8, self.outcomes)
        self.assertEqual(score.bonus_player, 7)
        self.assertEqual(score.captain_bonus, 0)

    def test_bench_boost_and_triple_captain(self):
        self.assertEqual(settle(self.xi, self.bench, 7, 8, self.outcomes, bench_boost=True).points, 32)
        self.assertEqual(settle(self.xi, self.bench, 7, 8, self.outcomes, triple_captain=True).points, 26)
        with self.assertRaises(ValueError):
            settle(self.xi, self.bench, 7, 8, self.outcomes, bench_boost=True, triple_captain=True)


    def test_dedicated_captain_model_uses_joint_appearance_scenarios(self):
        first, second = dict(self.outcomes), dict(self.outcomes)
        first[7] = Outcome("MID", 10, True)
        first[8] = Outcome("MID", 0, False)
        second[7] = Outcome("MID", 0, False)
        second[8] = Outcome("MID", 9, True)
        self.assertEqual(choose_captains(self.xi, ((0.6, first), (0.4, second))), (7, 8))
