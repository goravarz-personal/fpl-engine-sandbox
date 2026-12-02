import unittest

from research.tools.bench_resilience import captain_pair


class BenchResilienceTests(unittest.TestCase):
    def test_fallback_captain_can_justify_a_stronger_vice(self):
        scores = {1: 9, 2: 8, 3: 2}
        self.assertEqual(captain_pair((1, 2, 3), scores, {1: 0.3, 2: 0.95, 3: 1}), (1, 2))


    def test_certain_captain_uses_deterministic_tie_break_for_vice(self):
        scores = {1: 8, 2: 9, 3: 2}
        self.assertEqual(captain_pair((3, 2, 1), scores, {1: 1, 2: 1, 3: 1}), (2, 1))
