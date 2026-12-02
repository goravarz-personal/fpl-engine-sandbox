from collections import Counter
from pathlib import Path
import unittest

from fpl_engine.usage_inputs import official_usage_labels


class UsageInputsTests(unittest.TestCase):
    source = Path(__file__).resolve().parents[1] / "research/sources/official/2026-27-gw14-2026-12-02.zip"
    digest = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"

    def test_real_gw14_bundle_binds_checked_prior_labels_only(self):
        source = (Path(__file__).resolve().parents[1]
                  / "research/sources/official/2026-27-gw14-2026-12-02.zip")
        digest = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"
        snapshot, labels = official_usage_labels(source, digest)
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
