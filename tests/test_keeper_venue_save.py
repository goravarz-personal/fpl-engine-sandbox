from types import SimpleNamespace
import unittest

from research.tools.keeper_venue_save import evaluate, save_rates


class KeeperVenueSaveTests(unittest.TestCase):
    def test_requires_same_club_support_and_neutral_fallback(self):
        prior = [{"keeper": 1, "club": 7, "saves": 3, "opposing_team_shots_on_target": 6}] * 3
        self.assertEqual(save_rates(prior, 1, 7, None), (3, 3))
        self.assertEqual(save_rates(prior, 1, 7, 4), (3, 2))
        self.assertIsNone(save_rates(prior, 1, 8, 4))

    def test_alias_free_pairs_use_backup_when_the_selected_keeper_is_absent(self):
        estimates = {1: {"recent_five": 3, "venue": 5, "saves": None, "fixture": 1},
                     2: {"recent_five": 4, "venue": 4, "saves": None, "fixture": 2}}
        actual = {1: SimpleNamespace(appeared=False, points=0),
                  2: SimpleNamespace(appeared=True, points=6)}
        report = evaluate(estimates, [(1, 2)], actual, [], 10)
        self.assertEqual(report["starter_changes"], 1)
        self.assertEqual(report["pair_points_delta"], 0)

    def test_recent_receipts_cannot_enter_earlier_deadlines(self):
        from research.tools.appearance_checkpoint import GW14, SHA14
        from research.tools.keeper_opportunity_coverage import run
        from research.tools.keeper_venue_save import deadline_history
        from fpl_engine.input_archive import read_input_archive

        snapshot, _ = read_input_archive(GW14, SHA14)
        history = run(with_timestamps=True)["observations"]
        self.assertEqual(len(history), 230)
        self.assertEqual(deadline_history(snapshot, history), [])

    def test_strict_plan_preserves_recent_five_on_late_inputs(self):
        from research.tools.appearance_checkpoint import GW14, SHA14
        from research.tools.keeper_opportunity_coverage import run
        from research.tools.keeper_venue_save import plan
        from fpl_engine.input_archive import read_input_archive

        snapshot, receipts = read_input_archive(GW14, SHA14)
        history = run(with_timestamps=True)["observations"]
        candidates, pairs = plan(snapshot, receipts, {}, history)
        self.assertTrue(candidates)
        self.assertFalse(pairs)
        self.assertTrue(all(p["venue"] == p["recent_five"] for p in candidates.values()))
