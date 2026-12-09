import unittest

from research.tools.manager_tactics import run


class ManagerTacticsTest(unittest.TestCase):
    def test_directional_fixture_counts_and_no_cross_manager_transitions(self):
        report = run()
        profiles = report["club_manager_profiles"]
        self.assertEqual(sum(row["matches"] for row in profiles), 240)
        self.assertEqual(sum(row["fixtures"] for row in report["directed_manager_meetings"]), 240)
        self.assertEqual(sum(row["same_manager_adjacent_transitions"] for row in profiles), 218)
