import unittest

from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState, apply_chip
from fpl_engine.transfers import SquadState, TransferDecision


class ChipTests(unittest.TestCase):
    def setUp(self):
        self.original = SquadState(((1, 50),), 12, 3)
        self.updated = SquadState(((2, 51),), 11, 1)
        self.plan = TransferDecision((2,), (1,), self.updated, 0, (), 0)
        self.rules = ChipRules(
            (Allowance(Chip.FREE_HIT, 1, 19), Allowance(Chip.FREE_HIT, 20, 38),
             Allowance(Chip.WILDCARD, 1, 19)),
            preserve_saved_transfers=True,
        )

    def test_free_hit_restores_original_squad_and_resets_allowance_next_window(self):
        history, state = apply_chip(
            self.rules, ChipState(), 10, Chip.FREE_HIT, self.original, self.plan
        )
        self.assertEqual(state, self.original)
        with self.assertRaisesRegex(ValueError, "allowance exhausted"):
            apply_chip(self.rules, history, 11, Chip.FREE_HIT, self.original, self.plan)
        apply_chip(self.rules, history, 20, Chip.FREE_HIT, self.original, self.plan)

    def test_wildcard_retains_new_squad_and_saved_free_transfers(self):
        _, state = apply_chip(
            self.rules, ChipState(), 10, Chip.WILDCARD, self.original, self.plan
        )
        self.assertEqual(state, SquadState(((2, 51),), 11, 3))
