from pathlib import Path
import unittest

from fpl_engine.role_evidence import official_roles, role_ranks, role_transitions


class RoleEvidenceTests(unittest.TestCase):
    def test_replay_preserves_unknown_ranks_and_compares_only_ordered_receipts(self):
        root = Path(__file__).resolve().parents[1] / "experiments" / "prospective"
        earlier, later = (official_roles(root / f"2026-27-gw{week}") for week in (13, 14))
        report = role_transitions(earlier, later)
        self.assertGreater(report["same_club_players"], 0)
        penalty = report["fields"]["penalties_order"]
        self.assertLess(penalty["paired_known"], report["same_club_players"])
        with self.assertRaisesRegex(ValueError, "ordered"):
            role_transitions(later, earlier)
        self.assertEqual(role_ranks({}), (None, None, None))
        with self.assertRaisesRegex(ValueError, "positive integers"):
            role_ranks({"penalties_order": 0})
