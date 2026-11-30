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
