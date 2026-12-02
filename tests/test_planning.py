import unittest
from datetime import datetime, timedelta, timezone

from fpl_engine.forecast import Fixture, Forecast, Observation, Player
from fpl_engine.planning import plan_deadline, plan_sequence
from fpl_engine.transfers import SquadState


class PlanningTests(unittest.TestCase):
    def setUp(self):
        positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
        self.players = tuple(
            Player(i, i // 3, position, 49 if 3 <= i < 7 else 50) for i, position in enumerate(positions)
        ) + (Player(15, 5, "DEF", 50),)
        self.state = SquadState(tuple((i, 50) for i in range(15)), 0, 1)

    def test_moves_at_different_deadlines_and_compares_supported_horizons(self):
        forecasts = tuple(
            Forecast(player, (1,) * 8) for player in self.players
        )
        forecasts = forecasts[:-1] + (Forecast(self.players[-1], (1, 8, 1, 1, 1, 1, 1, 1)),)
        forecasts = forecasts[:2] + (
            Forecast(self.players[2], (5, 0, 9, 9, 9, 9, 9, 9)),
        ) + forecasts[3:]
        for horizon in (1, 3, 5, 6, 8):
            with self.subTest(horizon=horizon):
                result = plan_sequence(forecasts, self.state, horizon)
                self.assertEqual(len(result.weeks), horizon)
                self.assertEqual(result.weeks[0].incoming, ())
                self.assertEqual(result.net_expected_points,
                                 sum(week.net_expected_points for week in result.weeks))
                if horizon >= 3:
                    self.assertEqual(result.weeks[1].incoming, (15,))
                    self.assertEqual(result.weeks[2].incoming, (2,))
                    self.assertEqual(result.weeks[2].hit_points, 0)

    def test_uses_predeadline_universe_only(self):
        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        capture = deadline - timedelta(hours=1)
        history = tuple(
            Observation(p.player_id, p.position, 1, 11, 1, capture) for p in self.players
        ) + (Observation(99, "DEF", 2, 12, 99, deadline),)
        inputs = {
            "start_week": 12,
            "deadline": deadline,
            "players_captured_at": capture,
            "fixtures_captured_at": capture,
            "players": self.players,
            "fixtures": (Fixture(1, 12, 0, 1),),
            "covered_weeks": frozenset(range(12, 20)),
            "history": history,
        }
        result = plan_deadline(self.state, 1, **inputs)
        self.assertEqual(result.weeks[0].incoming, ())
        self.assertNotIn(99, result.weeks[0].weekly_lineups[0])
        with self.assertRaisesRegex(ValueError, "strictly precede"):
            plan_deadline(self.state, 1, **(inputs | {"players_captured_at": deadline}))

    def test_horizon_comparison_settles_labels_after_choosing_the_xi(self):
        from fpl_engine.evaluation import DeadlineSnapshot, EvaluationRound, compare_horizons

        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        capture = deadline - timedelta(hours=1)
        snapshot = DeadlineSnapshot(
            12, deadline, capture, capture, self.players, (Fixture(1, 12, 0, 1),),
            frozenset(range(12, 20)),
            tuple(Observation(p.player_id, p.position, 2, 11, 1, capture)
                  for p in self.players),
        )
        labels = dict.fromkeys((p.player_id for p in self.players), 2)
        scores = compare_horizons((EvaluationRound(snapshot, labels),), self.state)
        modified = compare_horizons(
            (EvaluationRound(snapshot, {**labels, 15: 99}),), self.state,
        )
        self.assertEqual(tuple(scores), (1, 3, 5, 6, 8))
        self.assertEqual(scores, modified)
        self.assertTrue(all(entries[0].net_xi_points == 22 for entries in scores.values()))
        with self.assertRaisesRegex(ValueError, "Missing realized outcomes"):
            compare_horizons((EvaluationRound(snapshot, {}),), self.state)

    def test_last_round_settles_autosubs_and_vice_from_frozen_selections(self):
        from fpl_engine.evaluation import DeadlineSnapshot, EvaluationRound, compare_horizons

        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        capture = deadline - timedelta(hours=1)
        owned = self.players[:-1]
        snapshot = DeadlineSnapshot(
            38, deadline, capture, capture, owned, (Fixture(1, 38, 0, 1),),
            frozenset({38}),
            (Observation(0, "GK", 2, 37, 10, capture, True),
             Observation(1, "GK", 2, 37, 2, capture, True),
             Observation(2, "DEF", 2, 37, 3, capture, True),
             Observation(3, "DEF", 2, 37, 2, capture, True),
             Observation(7, "MID", 2, 37, 2, capture, True),
             Observation(12, "FWD", 2, 37, 2, capture, True)),
        )
        labels = {p.player_id: 2 for p in owned}
        labels[0] = 0
        rounds = (EvaluationRound(snapshot, labels, frozenset(labels) - {0}),)
        results = compare_horizons(rounds, self.state)
        for scores in results.values():
            score = scores[0]
            self.assertEqual(score.net_points, 24)
            self.assertIn((0, 1), score.official_score.substitutions)
            self.assertEqual(score.official_score.bonus_player, 2)

    def test_chip_policy_uses_available_bench_boost_and_scores_full_squad(self):
        from dataclasses import replace
        from fpl_engine.chips import Allowance, Chip, ChipRules, SeasonRules
        from fpl_engine.evaluation import DeadlineSnapshot, EvaluationRound, compare_horizons

        deadline = datetime(2026, 11, 27, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        owned = self.players[:-1]
        snapshot = DeadlineSnapshot(
            38, deadline, early, early, owned,
            (Fixture(1, 38, 0, 1), Fixture(2, 38, 2, 3), Fixture(3, 38, 4, 5)),
            frozenset({38}), tuple(Observation(p.player_id, p.position, 9, 37, 2, early)
                                   for p in owned),
        )
        labels = {p.player_id: 2 for p in owned}
        rounds = (EvaluationRound(snapshot, labels, frozenset(labels)),)
        rules = ChipRules((Allowance(Chip.BENCH_BOOST, 38, 38),), True)
        profile = SeasonRules("test", "controlled rule scenario", 38, 5, 4, rules)
        with self.assertRaisesRegex(ValueError, "season does not match"):
            compare_horizons(rounds, self.state, season_rules=profile)
        rounds = (replace(rounds[0], snapshot=replace(snapshot, season="test")),)
        results = compare_horizons(rounds, self.state, season_rules=profile, include_hold_baseline=True)
        baseline = results.pop("hold")[0]
        self.assertEqual(baseline.net_points, 24)
        self.assertIsNone(baseline.chip)
        self.assertEqual(baseline.transfers, 0)
        for entries in results.values():
            self.assertEqual(entries[0].chip, Chip.BENCH_BOOST)
            self.assertEqual(entries[0].net_points, 32)

    def test_equal_capped_options_solve_once_without_changing_the_plan(self):
        from unittest.mock import patch
        from fpl_engine.transfers import optimize

        forecasts = tuple(Forecast(player, (i + 1,)) for i, player in enumerate(self.players))
        expected = optimize(forecasts, self.state, 1, max_transfers=0)
        with patch("fpl_engine.planning.optimize", wraps=optimize) as solver:
            actual = plan_sequence(forecasts, self.state, 1, max_transfers=0, free_only=True)
        self.assertEqual(actual.weeks, (expected,))
        solver.assert_called_once()

    def test_two_week_beam_against_exhaustive_reduced_squad_oracle(self):
        from itertools import combinations

        from fpl_engine.scoring import Outcome, legal_formation

        rows = tuple(Forecast(player, (1, 1)) for player in self.players)
        rows = (rows[:2] + (Forecast(self.players[2], (9, 0)),)
                + rows[3:-1] + (Forecast(self.players[-1], (0, 8)),))
        positions = {row.player.player_id: Outcome(row.player.position, 0, True) for row in rows}
        baseline = frozenset(dict(self.state.purchase_prices))
        squads = (baseline, baseline - {2} | {15})
        # The only allowed external player costs 50. Defenders 3–6 sell
        # below that price, so the only affordable one-for-one move is 2↔15.
        outcomes, captain_outcomes = {}, {}
        for squad in squads:
            for week in (0, 1):
                lineups = [tuple(rows[p].weekly_points[week] for p in lineup)
                           for lineup in combinations(squad, 11) if legal_formation(lineup, positions)]
                outcomes[squad, week] = max(map(sum, lineups))
                captain_outcomes[squad, week] = max(sum(lineup) + max(lineup) for lineup in lineups)
        exact = max(outcomes[first, 0] + outcomes[second, 1]
                    for first in squads for second in squads)
        tested = plan_sequence(rows, self.state, 2, free_only=True)
        self.assertEqual(exact, 37)
        self.assertEqual(tested.net_expected_points, exact)
        self.assertEqual(tuple(week.incoming for week in tested.weeks), ((), (15,)))

        captain_exact = max(captain_outcomes[first, 0] + captain_outcomes[second, 1]
                            for first in squads for second in squads)
        captain_tested = plan_sequence(rows, self.state, 2, free_only=True, include_captain=True)
        self.assertEqual(captain_exact, 54)
        self.assertEqual(captain_tested.net_expected_points, captain_exact)
