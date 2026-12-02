import unittest

import pandas as pd

from research.tools.continuous_ownership import retained_candidates


class OwnershipReplayTests(unittest.TestCase):
    def test_verified_blank_carry_does_not_restore_a_missing_active_player(self):
        earlier = pd.DataFrame([
            {"id": 1, "week": 27, "team_name": "Blank", "price": 50},
            {"id": 1, "week": 28, "team_name": "Blank", "price": 51},
            {"id": 2, "week": 28, "team_name": "Active", "price": 60},
            {"id": 3, "week": 29, "team_name": "Active", "price": 49},
        ])
        eligible = retained_candidates(earlier[earlier.week == 29], earlier, 30, {"Blank": {}, "Active": {29: 1}})
        self.assertEqual(dict(zip(eligible.id, eligible.price)), {3: 49, 1: 51})
