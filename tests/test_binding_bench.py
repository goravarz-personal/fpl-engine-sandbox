import unittest

from fpl_engine.forecast import Player
from research.tools.binding_bench import affordable_upgrades


class BindingBenchTests(unittest.TestCase):
    def test_upgrade_requires_budget_eligibility_and_open_club_slot(self):
        players = {p.player_id: p for p in (
            Player(1, 1, "MID", 40), Player(2, 2, "GK", 40),
            Player(3, 2, "DEF", 40), Player(4, 2, "FWD", 40),
            Player(5, 2, "MID", 40), Player(6, 3, "MID", 42),
            Player(7, 3, "MID", 43), Player(8, 3, "MID", 40, buyable=False),
        )}
        self.assertEqual(affordable_upgrades(players, dict.fromkeys((1, 2, 3, 4), 40), 2,
                                            {pid: pid for pid in players}), 1)
