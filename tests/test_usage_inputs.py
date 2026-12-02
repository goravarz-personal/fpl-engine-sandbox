from collections import Counter
from pathlib import Path
import unittest

from fpl_engine.usage_inputs import official_usage_labels


class UsageInputsTests(unittest.TestCase):
    source = Path(__file__).resolve().parents[1] / "research/sources/official/2026-27-gw14-2026-12-02.zip"
    digest = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"

    def test_real_gw14_bundle_binds_checked_prior_labels_only(self):
        snapshot, labels = official_usage_labels(self.source, self.digest)
        self.assertEqual(snapshot.week, 14)
        self.assertEqual(len(labels), 2691)
        self.assertEqual(len({label.player_id for label in labels}), 675)
        self.assertEqual(sorted(Counter(label.week for label in labels).values()), [670, 672, 674, 675])
        self.assertTrue(all(label.week < snapshot.week and label.available_at < snapshot.deadline
                            for label in labels))
        self.assertEqual(len(labels), len({(row.player_id, row.fixture_id) for row in labels}))

    def test_checked_real_labels_produce_one_forecast_per_player_without_freezing(self):
        from fpl_engine.forecast import forecast
        from fpl_engine.usage_blend import blend_usage

        path = self.source
        snapshot, labels = official_usage_labels(path, self.digest)
        base = forecast(start_week=snapshot.week, deadline=snapshot.deadline,
                        players_captured_at=snapshot.players_captured_at,
                        fixtures_captured_at=snapshot.fixtures_captured_at,
                        players=snapshot.players, fixtures=snapshot.fixtures,
                        covered_weeks=snapshot.covered_weeks, history=snapshot.history,
                        forecast_weeks=1, gameweek_form="recent_five")
        blend = blend_usage(snapshot, base, labels)
        self.assertEqual([entry.player for entry in blend], list(snapshot.players))
        self.assertTrue(any(a.weekly_points != b.weekly_points for a, b in zip(base, blend)))

    def test_live_pair_freezes_matching_official_inputs_in_a_temporary_rehearsal(self):
        import json
        from datetime import timedelta
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch

        from fpl_engine.chips import Allowance, Chip, ChipRules, SeasonRules
        from fpl_engine.input_archive import read_input_archive
        from fpl_engine.live import freeze_live_plan
        from fpl_engine.manager import manual_state

        root = Path(__file__).resolve().parents[1]
        snapshot, captures = read_input_archive(self.source, self.digest)
        profile = json.loads((root / "configs/official-2026-27.json").read_bytes())
        chip = profile["chips"]
        rules = SeasonRules(snapshot.season, profile["source"], profile["final_week"],
                            profile["free_transfer_cap"], profile["hit_cost"], ChipRules(
                                tuple(Allowance(Chip(row["chip"]), row["first_week"], row["last_week"],
                                                row.get("count", 1)) for row in chip["allowances"]),
                                chip["preserve_saved_transfers"], chip["free_hit_min_gap"]))
        config = json.loads((root / "experiments/protocols/usage-blend-template.json").read_bytes())
        state, _ = manual_state(config["squad"], rules, snapshot.week)
        with TemporaryDirectory() as directory, patch("fpl_engine.weekly.datetime") as clock:
            clock.now.return_value = snapshot.deadline - timedelta(minutes=1)
            a, b = (Path(directory) / name for name in ("candidate.json", "benchmark.json"))
            freeze_live_plan(a, feed=Mock(capture=Mock(return_value=captures)), token=None,
                             season=snapshot.season, week=snapshot.week, deadline=snapshot.deadline,
                             model_revision="offline-regression", squad=state, horizon=1, rules=rules,
                             benchmark_destination=b, benchmark_policy="matched_lag",
                             prior_fixtures=0, free_only=True, usage_blend_trial=True)
            actual, baseline = (json.loads(p.read_bytes()) for p in (a, b))
        for key in ("input_digests", "initial_state_sha256"):
            self.assertEqual(actual[key], baseline[key])
        self.assertNotEqual(actual["player_forecasts"], baseline["player_forecasts"])
        for item in (actual, baseline):
            self.assertIsNone(item["chip"])
            self.assertEqual(item["hit_points"], 0)
