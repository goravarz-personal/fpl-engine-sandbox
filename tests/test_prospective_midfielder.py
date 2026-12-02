from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fpl_engine.forecast import Fixture, Forecast, Player
from fpl_engine.transfers import SquadState
from research.tools.prospective_midfielder import admitted_origin, pair_projections, plan_pair


class ProspectiveMidfielderTests(unittest.TestCase):
    def test_keeps_verified_prices_and_leaves_doubles_and_non_midfield_unchanged(self):
        now = datetime.now(timezone.utc)
        people = (Player(1, 1, "MID", 55), Player(2, 2, "MID", 60), Player(3, 1, "DEF", 45))
        snap = SimpleNamespace(week=19, players=people, fixtures=(
            Fixture(12, 19, 1, 2, now), Fixture(13, 19, 2, 3, now)))
        base = tuple(Forecast(person, (4.0,)) for person in people)
        pair = pair_projections(snap, base, {(2, True): 1.15})
        self.assertEqual(pair["recent_five"], base)
        self.assertAlmostEqual(pair["midfield_opponent"][0].weekly_points[0], 4.6)
        self.assertEqual(pair["midfield_opponent"][1:], base[1:])

    def test_early_reservation_is_rejected_before_reading_source(self):
        with patch("research.tools.prospective_midfielder.read_input_archive") as source:
            with self.assertRaisesRegex(ValueError, "reserved origins"):
                admitted_origin(None, "", season="2026-27", week=17, reserved_weeks=(15, 16, 17), opening_week=17)
            with self.assertRaisesRegex(ValueError, "predecessor"):
                admitted_origin(None, "", season="2026-27", week=20,
                                reserved_weeks=(15, 16, 17), opening_week=18, previous_week=18)
            source.assert_not_called()

    def test_identical_opening_resources_then_independent_free_only_states(self):
        module = "research.tools.prospective_midfielder"
        forecasts = {"recent_five": ("A",), "midfield_opponent": ("B",)}
        opening = SquadState(((3, 80),), 100, 1)
        challenger = SquadState(((7, 100),), 80, 2)
        with patch(f"{module}.draft_squad", return_value=opening) as draft, patch(f"{module}.optimize") as solve:
            plan_pair(forecasts, free_transfer_cap=5)
            draft.assert_called_once_with(("A",), 1000)
            self.assertEqual([call.args[1] for call in solve.call_args_list], [opening, opening])
            solve.reset_mock()
            plan_pair(forecasts, free_transfer_cap=5,
                      previous={"recent_five": opening, "midfield_opponent": challenger})
            self.assertEqual([call.args[1] for call in solve.call_args_list], [opening, challenger])
            self.assertEqual([call.kwargs["max_transfers"] for call in solve.call_args_list], [1, 2])

    def test_real_solver_plans_both_paths_with_legal_hypothetical_resources(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        people = tuple(Player(i, i % 5 + 1, position, 50)
                       for i, position in enumerate(positions, 1))
        base = tuple(Forecast(person, (float(person.player_id),)) for person in people)
        result = plan_pair(dict.fromkeys(("recent_five", "midfield_opponent"), base),
                           free_transfer_cap=5)
        for decision in result.values():
            self.assertEqual(len(decision.state.purchase_prices), 15)
            self.assertEqual(decision.state.bank_tenths, 250)
            self.assertEqual(decision.state.free_transfers, 2)
            self.assertEqual(decision.hit_points, 0)
        self.assertEqual(result["recent_five"], result["midfield_opponent"])
