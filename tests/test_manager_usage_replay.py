from types import SimpleNamespace
import unittest

from research.tools.manager_usage_replay import same_manager_observations


class ManagerUsageReplayTests(unittest.TestCase):
    def test_only_same_manager_named_player_appearances_are_used(self):
        reports = [SimpleNamespace(club=2, fixture_id=fid, kickoff=fid, manager=manager)
                   for fid, manager in ((1, "old"), (2, "new"), (3, "new"), (4, "new"))]
        labels = [SimpleNamespace(fixture_id=fid, player_id=9, starts=0, minutes=0)
                  for fid in range(1, 5)]
        squads = {1: {9: {2}}, 2: {9: {2}}, 3: {9: {2, 4}}, 4: {}}
        self.assertEqual(same_manager_observations(labels, reports, squads, 2), [(0, 0)])
