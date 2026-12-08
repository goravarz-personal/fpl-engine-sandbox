from datetime import datetime, timezone
import unittest

from research.tools.venue_shot_replay import training_rows


class VenueShotReplayTests(unittest.TestCase):
    def test_target_and_changed_time_do_not_enter_training(self):
        when = "2026-12-02T12:00:00Z"
        fixtures = {fid: {"event": week, "kickoff_time": stamp, "finished": True}
                    for fid, week, stamp in ((1, 11, when), (2, 12, when), (3, 11, "2026-12-01T12:00:00Z"))}
        rows = {str(fid): {"kickoff": when, "teams": {"id": fid}} for fid in fixtures}
        cutoff = datetime(2026, 12, 3, tzinfo=timezone.utc)
        self.assertEqual(list(training_rows(fixtures, rows, 12, cutoff)), [(fixtures[1], {"id": 1})])
