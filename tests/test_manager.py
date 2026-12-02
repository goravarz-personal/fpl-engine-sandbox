import unittest

from fpl_engine.chips import Allowance, Chip, ChipRules, SeasonRules
from fpl_engine.manager import manual_state


class ManualManagerTests(unittest.TestCase):
    def setUp(self):
        self.rules = SeasonRules("test", "fixture", 38, 5, 4,
                                 ChipRules((Allowance(Chip.WILDCARD, 2, 19),), True))
        self.state = {"purchase_prices": [(i, 50) for i in range(1, 16)],
                      "bank_tenths": 15, "free_transfers": 2, "played_chips": [(3, "wildcard")]}

    def test_does_not_infer_private_fields(self):
        for field in self.state:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                manual_state({k: v for k, v in self.state.items() if k != field}, self.rules, 13)

    def test_preserves_purchases_balance_and_chip_usage(self):
        squad, ledger = manual_state(self.state, self.rules, 13)
        self.assertEqual(squad.bank_tenths, 15)
        self.assertEqual(squad.free_transfers, 2)
        self.assertEqual(squad.purchase_prices, tuple(self.state["purchase_prices"]))
        self.assertEqual(ledger.played, ((3, Chip.WILDCARD),))
        with self.assertRaisesRegex(ValueError, "precede"):
            manual_state(self.state, self.rules, 3)
