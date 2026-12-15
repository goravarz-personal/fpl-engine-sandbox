from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fpl_engine.input_archive import read_input_archive
from fpl_engine.providers import structured_from_source
from research.tools.appearance_checkpoint import GW13, SHA13
from research.tools.opponent_components import context_coverage


class HistoricalMatchSheetTests(unittest.TestCase):
    def test_source_checked_match_uses_bound_fixture_and_unmodified_receipt_cutoff(self):
        snapshot, _ = read_input_archive(GW13, SHA13)
        with patch("fpl_engine.providers._structured_receipts") as collector:
            structured_from_source(GW13, SHA13, 77, snapshot.deadline, Path("unused"))
            season, fixture, _, _, cutoff, _, identity = collector.call_args.args
            self.assertEqual(season, snapshot.season)
            self.assertEqual(fixture["id"], 77)
            self.assertEqual(cutoff, snapshot.deadline)
            self.assertEqual(identity, {"input_sha256": SHA13})

    def test_additional_archive_digest_rejected(self):
        import json

        snapshot, captures = read_input_archive(GW13, SHA13)
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        with TemporaryDirectory() as root:
            path = Path(root) / "contents.zip"
            path.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                context_coverage(snapshot, bootstrap, additional_archives=[("extra", path, "0" * 64)])

    def test_new_match_sheets_are_not_backdated_into_gw14(self):
        import json

        from research.tools.appearance_checkpoint import GW14, SHA14

        snapshot, captures = read_input_archive(GW14, SHA14)
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        match_squads = {}
        path = Path("experiments/context/gw8-received-2026-12-08/captures.zip")
        digest = "9eeb25dd2e4b9a5192e54487cd5eedb24bf6309c57eaf10a2f080a9b98c12bcd"
        report = context_coverage(snapshot, bootstrap, match_squads=match_squads,
                                  additional_archives=[("gw8", path, digest)])
        self.assertEqual(report["archive_sha256"]["gw8"], digest)
        self.assertNotIn(77, match_squads)
        self.assertEqual(len(match_squads), 40)

    def test_checked_context_accepts_the_confirmed_same_round_kickoff(self):
        from fpl_engine.providers import structured_from_settlement
        from research.tools.appearance_checkpoint import GW14, SHA14
        from research.tools.scoring_distribution import checked_receipts

        snapshot, _ = read_input_archive(GW14, SHA14)
        with patch("fpl_engine.providers._structured_receipts") as collector:
            structured_from_settlement(GW14, SHA14, checked_receipts(), 137, snapshot.deadline, Path("unused"))
            _, match, _, _, _, _, identity = collector.call_args.args
            self.assertEqual(match["event"], 14)
            self.assertEqual(match["kickoff_time"], "2026-12-05T16:35:00Z")
            self.assertEqual(identity["input_sha256"], SHA14)
