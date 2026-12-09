import unittest

from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW14, ROOT, SHA14
from research.tools.club_dependence_audit import compare
from research.tools.joint_score_distribution import read_checked


class ClubDependenceAuditTest(unittest.TestCase):
    def test_compares_seeded_draws_on_the_same_checked_players(self):
        origin, _ = read_input_archive(GW14, SHA14)
        labels = read_checked(ROOT / "gw14-checked-receipts.zip")
        report = compare(origin, labels, draws=8)
        self.assertEqual(report, compare(origin, labels, draws=8))
        self.assertEqual(report["players"], 604)
        self.assertEqual(report["candidate"]["draws"], report["benchmark"]["draws"])
