import unittest

from research.tools.wildcard_deadline_paths import carry_decision


class WildcardDeadlinePathTests(unittest.TestCase):
    def test_wildcard_consumption_carries_paid_basis_bank_and_transfers(self):
        settings = {"purchase_prices": [(1, 53), (2, 47)], "played_chips": [[5, "free_hit"]]}
        move = {"outgoing": [{"id": 2}], "incoming": [{"id": 3, "cost": 51}],
                "bank_tenths": 10, "carried_bank_tenths": 10, "next_free_transfers": 2,
                "chip": "wildcard"}
        self.assertEqual(carry_decision(settings, move, 13), {
            "current_gameweek": 14, "purchase_prices": [(1, 53), (3, 51)],
            "bank_tenths": 10, "free_transfers": 2, "played_chips": [[5, "free_hit"], [13, "wildcard"]],
        })
        self.assertEqual(settings["played_chips"], [[5, "free_hit"]])
