from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Fixture
from research.tools.venue_shot_features import feature_windows


class VenueShotFeaturesTests(unittest.TestCase):
    def test_window_requires_three_bound_matches_and_receipt_before_deadline(self):
        deadline = datetime(2026, 12, 8, tzinfo=timezone.utc)
        kickoff = deadline - timedelta(days=2)
        snapshot = SimpleNamespace(deadline=deadline, week=14,
                                   fixtures=tuple(Fixture(i, 8+i, 1, 2, kickoff, True) for i in range(1, 4)))
        bootstrap = {"teams": [{"id": 1, "code": 3}, {"id": 2, "code": 5}]}
        reports = {str(i): {"kickoff": kickoff.isoformat(),
                            "available_at": (deadline - timedelta(days=1)).isoformat(),
                            "teams": {"home": {"provider_team_id": "3", "xg": i},
                                      "away": {"provider_team_id": "5", "xg": 1}}} for i in range(1, 4)}
        self.assertEqual(feature_windows(snapshot, bootstrap, reports)[1, "home"]["for_xg"],
                         {"rate": 2.0, "matches": 3})
        reports["3"]["available_at"] = deadline.isoformat()
        self.assertFalse(feature_windows(snapshot, bootstrap, reports))

    def test_matchup_rate_uses_other_venue_and_preserves_missing_values(self):
        from research.tools.venue_shot_features import matchup_rate

        fixture = Fixture(1, 15, 1, 2)
        windows = {(1, "home"): {"for_xg": {"rate": 2.0}},
                   (2, "away"): {"against_xg": {"rate": 1.0}}}
        self.assertEqual(matchup_rate(windows, fixture, 1, "xg"), 1.5)
        self.assertIsNone(matchup_rate(windows, fixture, 2, "xg"))
        with self.assertRaisesRegex(ValueError, "absent"):
            matchup_rate(windows, fixture, 3, "xg")
