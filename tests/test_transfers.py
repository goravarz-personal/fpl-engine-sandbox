import unittest

from fpl_engine.forecast import Forecast, Player
from fpl_engine.transfers import SquadState, optimize, sale_price


class TransferTests(unittest.TestCase):
    def setUp(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        self.forecasts = tuple(
            Forecast(Player(i, i // 3, position, 52 if i == 2 else 50),
                     (0 if i == 2 else 1,) * 8)
            for i, position in enumerate(positions)
        )
        self.incoming = Forecast(Player(15, 6, "DEF", 53), (5,) * 8)
        self.paid = tuple((i, 50) for i in range(15))

    def test_sells_at_realized_price_and_carries_basis_and_hits(self):
        decision = optimize(
            self.forecasts + (self.incoming,), SquadState(self.paid, 2, 0), 3,
        )
        self.assertEqual(decision.incoming, (15,))
        self.assertEqual(decision.outgoing, (2,))
        self.assertEqual(decision.hit_points, 4)
        self.assertEqual(decision.state.bank_tenths, 0)
        self.assertEqual(decision.state.free_transfers, 1)
        self.assertEqual(dict(decision.state.purchase_prices)[15], 53)
        self.assertEqual(decision.net_expected_points, 41)
        for lineup in decision.weekly_lineups:
            self.assertEqual(len(lineup), 11)
            self.assertIn(15, lineup)

    def test_totals_include_multiple_paid_transfers(self):
        second = Forecast(Player(16, 6, "MID", 50), (5,) * 8)
        decision = optimize(
            self.forecasts + (self.incoming, second), SquadState(self.paid, 2, 0), 3,
        )
        self.assertEqual(decision.incoming, (15, 16))
        self.assertEqual(decision.hit_points, 8)
        self.assertEqual(decision.net_expected_points, 49)

    def test_budget_blocks_move_and_respects_transfer_cap(self):
        decision = optimize(
            self.forecasts + (self.incoming,), SquadState(self.paid, 1, 5), 3,
        )
        self.assertEqual(decision.incoming, ())
        self.assertEqual(decision.state.bank_tenths, 1)
        self.assertEqual(decision.state.free_transfers, 5)

    def test_preserves_free_transfers_when_scores_are_equal(self):
        alternative = Forecast(Player(15, 6, "DEF", 50), (1,) * 8)
        decision = optimize(self.forecasts + (alternative,), SquadState(self.paid, 0, 1), 3)
        self.assertEqual(decision.incoming, ())
        self.assertEqual(decision.state.free_transfers, 2)

    def test_sale_price_rounds_down_gains_and_takes_full_loss(self):
        self.assertEqual(sale_price(50, 53), 51)
        self.assertEqual(sale_price(50, 47), 47)

    def test_does_not_buy_a_player_marked_ineligible(self):
        from dataclasses import replace

        ineligible = replace(self.incoming, player=replace(self.incoming.player, buyable=False))
        decision = optimize(self.forecasts + (ineligible,), SquadState(self.paid, 2, 1), 3)
        self.assertEqual(decision.incoming, ())

    def test_hypothetical_initial_draft_is_legal_and_within_budget(self):
        from fpl_engine.transfers import draft_squad

        state = draft_squad(self.forecasts + (self.incoming,), 753)
        self.assertEqual(len(state.purchase_prices), 15)
        self.assertEqual(sum(dict(state.purchase_prices).values()) + state.bank_tenths, 753)
        self.assertEqual(state.free_transfers, 1)

    def test_budget_hold_benchmark_minimizes_legal_draft_cost(self):
        from fpl_engine.transfers import draft_squad

        forecasts = self.forecasts + (self.incoming,)
        projected = draft_squad(forecasts, 1000)
        baseline = draft_squad(forecasts, 1000, policy="budget_hold")
        self.assertGreater(baseline.bank_tenths, projected.bank_tenths)
        self.assertNotIn(self.incoming.player.player_id, dict(baseline.purchase_prices))

    def test_captain_copies_do_not_change_default_triple_captain_accounting(self):
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.transfers import SquadState, optimize

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, role, 50), (10 if i == 9 else 1,))
                          for i, role in enumerate(roles))
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        normal = optimize(forecasts, state, 1, max_transfers=0)
        bonus = optimize(forecasts, state, 1, max_transfers=0, include_captain=True)
        legacy_chip = optimize(forecasts, state, 1, max_transfers=0, extra_captain=True)
        both = optimize(forecasts, state, 1, max_transfers=0, extra_captain=True, include_captain=True)
        self.assertEqual([item.net_expected_points for item in (normal, bonus, legacy_chip, both)],
                         [20, 30, 30, 40])
