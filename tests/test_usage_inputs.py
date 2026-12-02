from pathlib import Path
import unittest

from fpl_engine.usage_inputs import official_usage_labels


class UsageInputsTests(unittest.TestCase):
    def test_real_gw14_bundle_binds_checked_prior_labels_only(self):
        source = (Path(__file__).resolve().parents[1]
                  / "research/sources/official/2026-27-gw14-2026-12-02.zip")
        digest = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"
        snapshot, labels = official_usage_labels(source, digest)
        self.assertEqual(snapshot.week, 14)
        self.assertGreater(len(labels), 2000)
        self.assertTrue(all(label.week < snapshot.week and label.available_at < snapshot.deadline
                            for label in labels))
        self.assertEqual(len(labels), len({(row.player_id, row.fixture_id) for row in labels}))
