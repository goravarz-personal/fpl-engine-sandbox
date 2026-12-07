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

    def test_chip_candidates_value_bench_and_restore_free_hit(self):
        from fpl_engine.chips import chip_options
        from fpl_engine.forecast import Forecast, Player

        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, pos, 50), (2, 2, 2))
                          for i, pos in enumerate(positions))
        forecasts += (Forecast(Player(15, 6, "DEF", 50), (3, 0, 0)),)
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 0)
        rules = ChipRules(tuple(Allowance(chip, 1, 19) for chip in Chip), True)
        options = {choice.chip: choice for choice in chip_options(
            forecasts, state, ChipState(), rules, 12, 3,
        )}
        self.assertEqual(set(options), {None, *Chip})
        self.assertEqual(options[Chip.BENCH_BOOST].expected_points, 74)
        self.assertEqual(options[Chip.TRIPLE_CAPTAIN].expected_points, 68)
        self.assertEqual(options[Chip.FREE_HIT].transfer.incoming, (15,))
        self.assertEqual(options[Chip.FREE_HIT].carried, state)

    def test_wildcard_can_optimize_the_same_captain_objective_as_free_moves(self):
        from fpl_engine.chips import chip_options
        from fpl_engine.forecast import Forecast, Player

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        players = tuple(Forecast(Player(i, i // 3, role, 50), (11 if role == "GK" else 9 if role == "DEF" else 5,))
                        for i, role in enumerate(roles))
        players += (Forecast(Player(15, 6, "DEF", 60), (13,)),
                    Forecast(Player(16, 7, "MID", 60), (10,)))
        state = SquadState(tuple((i, 50) for i in range(15)), 10, 0)
        rules = ChipRules((Allowance(Chip.WILDCARD, 12, 12),), True)
        _, xi_only = chip_options(players, state, ChipState(), rules, 12, 1, free_only=True)
        _, captain = chip_options(players, state, ChipState(), rules, 12, 1,
                                  free_only=True, include_captain=True)
        self.assertEqual(xi_only.transfer.incoming, (16,))
        self.assertEqual(captain.transfer.incoming, (15,))
        self.assertEqual(captain.transfer.hit_points, 0)
        self.assertEqual(captain.carried.free_transfers, state.free_transfers)

    def test_fixed_roster_sensitivity_constrains_ownership_without_forcing_xi(self):
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.transfers import optimize

        roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        pool = tuple(Forecast(Player(i, i // 3, role, 50), (0 if i == 2 else 5,))
                     for i, role in enumerate(roles))
        pool += (Forecast(Player(15, 6, "DEF", 50), (9,)),)
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        retained = optimize(pool, state, 1, require_roster=frozenset({2}))
        sold = optimize(pool, state, 1, exclude_roster=frozenset({2}))
        self.assertIn(2, dict(retained.state.purchase_prices))
        self.assertNotIn(2, retained.weekly_lineups[0])
        self.assertEqual(sold.outgoing, (2,))
        self.assertEqual(sold.incoming, (15,))
        with self.assertRaisesRegex(ValueError, "distinct known players"):
            optimize(pool, state, 1, require_roster=frozenset({2}), exclude_roster=frozenset({2}))

    def test_season_allocator_reserves_chips_for_better_compatible_weeks(self):
        from fpl_engine.chips import allocate_chips

        rules = ChipRules((Allowance(Chip.BENCH_BOOST, 1, 19),
                           Allowance(Chip.FREE_HIT, 1, 19),
                           Allowance(Chip.BENCH_BOOST, 20, 38)), True)
        selected = allocate_chips(rules, ChipState(), {
            (10, Chip.BENCH_BOOST): 3,
            (15, Chip.BENCH_BOOST): 8,
            (15, Chip.FREE_HIT): 10,
            (16, Chip.FREE_HIT): 1,
            (30, Chip.BENCH_BOOST): 12,
        })
        self.assertEqual(selected, ((10, Chip.BENCH_BOOST), (15, Chip.FREE_HIT),
                                    (30, Chip.BENCH_BOOST)))

    def test_free_hit_gap_applies_to_confirmed_and_projected_chip_use(self):
        from fpl_engine.chips import allocate_chips

        rules = ChipRules((Allowance(Chip.FREE_HIT, 19, 19),
                           Allowance(Chip.FREE_HIT, 20, 38)), True, free_hit_min_gap=2)
        opportunities = {(19, Chip.FREE_HIT): 10, (20, Chip.FREE_HIT): 12,
                         (21, Chip.FREE_HIT): 5}
        self.assertEqual(allocate_chips(rules, ChipState(), opportunities),
                         ((19, Chip.FREE_HIT), (21, Chip.FREE_HIT)))
        ledger = ChipState(((19, Chip.FREE_HIT),))
        with self.assertRaisesRegex(ValueError, "restricted gap"):
            apply_chip(rules, ledger, 20, Chip.FREE_HIT, self.original, self.plan)
        self.assertEqual(allocate_chips(rules, ledger, opportunities), ((21, Chip.FREE_HIT),))

    def test_rejects_overlapping_windows_and_rules_past_season_end(self):
        from fpl_engine.chips import SeasonRules

        with self.assertRaisesRegex(ValueError, "Overlapping"):
            ChipRules((Allowance(Chip.WILDCARD, 1, 19), Allowance(Chip.WILDCARD, 19, 38)), True)
        with self.assertRaisesRegex(ValueError, "final gameweek"):
            SeasonRules("test", "test evidence", 18, 5, 4, self.rules)

    def test_planner_reserves_chip_for_stronger_origin_forecast_without_committing_future(self):
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.planning import plan_chips

        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, pos, 50), (1, 3))
                          for i, pos in enumerate(positions))
        state = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        rules = ChipRules((Allowance(Chip.BENCH_BOOST, 12, 13),), True)
        projected = plan_chips(forecasts, state, 12, 1, rules=rules, inventory=ChipState())
        self.assertEqual(projected.schedule, ((13, Chip.BENCH_BOOST),))
        self.assertIsNone(projected.first.chip)
        self.assertEqual(projected.first.inventory.played, ())
        future = tuple(Forecast(f.player, (f.weekly_points[1],)) for f in forecasts)
        actual = plan_chips(future, projected.first.carried, 13, 1,
                            rules=rules, inventory=projected.first.inventory)
        self.assertEqual(actual.first.chip, Chip.BENCH_BOOST)

    def test_expiry_same_round_and_nonpreserving_transfer_rules(self):
        from dataclasses import replace

        rules = ChipRules((Allowance(Chip.WILDCARD, 2, 5),
                           Allowance(Chip.FREE_HIT, 5, 7)), False)
        with self.assertRaisesRegex(ValueError, "matching allowance"):
            apply_chip(rules, ChipState(), 1, Chip.WILDCARD, self.original, self.plan)
        ledger, state = apply_chip(rules, ChipState(), 5, Chip.WILDCARD, self.original, self.plan)
        self.assertEqual(state, replace(self.updated, free_transfers=1))
        with self.assertRaisesRegex(ValueError, "unique"):
            apply_chip(rules, ledger, 5, Chip.FREE_HIT, self.original, self.plan)
        with self.assertRaisesRegex(ValueError, "matching allowance"):
            apply_chip(rules, ledger, 6, Chip.WILDCARD, self.original, self.plan)
        with self.assertRaisesRegex(ValueError, "zero hits"):
            apply_chip(rules, ledger, 6, Chip.FREE_HIT, self.original,
                       replace(self.plan, hit_points=4))
        _, state = apply_chip(rules, ledger, 7, Chip.FREE_HIT, self.original, self.plan)
        self.assertEqual(state, replace(self.original, free_transfers=1))

    def test_bench_boost_can_transfer_for_a_scoring_bench_slot(self):
        from fpl_engine.chips import chip_options
        from fpl_engine.forecast import Forecast, Player

        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, pos, 50), (3 if i == 0 else 2,))
                          for i, pos in enumerate(positions))
        forecasts += (Forecast(Player(15, 5, "GK", 50), (2.5,)),)
        squad = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        rules = ChipRules((Allowance(Chip.BENCH_BOOST, 1, 19),), True)
        normal, boost = chip_options(forecasts, squad, ChipState(), rules, 12, 1)
        self.assertEqual(normal.transfer.incoming, ())
        self.assertEqual(boost.transfer.incoming, (15,))
        self.assertNotIn(15, boost.transfer.weekly_lineups[0])
        self.assertEqual(boost.expected_points, 31.5)

    def test_season_rollout_carries_ledger_and_scores_gross_minus_hits(self):
        from fpl_engine.chips import SeasonRules
        from fpl_engine.forecast import Forecast, Player
        from fpl_engine.planning import season_rollout

        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, pos, 50), (1, 3))
                          for i, pos in enumerate(positions))
        squad = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        rules = SeasonRules("test", "fixture", 13, 5, 4,
                            ChipRules((Allowance(Chip.BENCH_BOOST, 12, 13),), True))
        result = season_rollout(forecasts, squad, 12, 1, rules, ChipState(), max_transfers=0)
        self.assertEqual([row["chip"] for row in result["weeks"]], [None, Chip.BENCH_BOOST])
        self.assertEqual(result["projected_gross"], 60)
        self.assertEqual(result["projected_net"], result["projected_gross"] - result["hits"])
        captain_aware = season_rollout(forecasts, squad, 12, 2, rules, ChipState(),
                                       max_transfers=0, captain_aware=True)
        self.assertEqual(captain_aware["projected_gross"], 60)
        self.assertEqual([row["captain_bonus_proxy"] for row in captain_aware["weeks"]], [1, 3])
        self.assertEqual([row["chip"] for row in captain_aware["weeks"]], [None, Chip.BENCH_BOOST])

    def test_separate_scoring_chip_does_not_buy_for_the_bench(self):
        from fpl_engine.chips import chip_options
        from fpl_engine.forecast import Forecast, Player

        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        forecasts = tuple(Forecast(Player(i, i // 3, pos, 50), (3 if i == 0 else 2,))
                          for i, pos in enumerate(positions))
        forecasts += (Forecast(Player(15, 5, "GK", 50), (2.5,)),)
        squad = SquadState(tuple((i, 50) for i in range(15)), 0, 1)
        rules = ChipRules((Allowance(Chip.BENCH_BOOST, 1, 19),), True)
        _, separate = chip_options(forecasts, squad, ChipState(), rules, 12, 1, joint_lineup=False)
        _, joint = chip_options(forecasts, squad, ChipState(), rules, 12, 1, joint_lineup=True)
        self.assertEqual(separate.transfer.incoming, ())
        self.assertEqual(joint.transfer.incoming, (15,))
        self.assertGreater(joint.expected_points, separate.expected_points)
