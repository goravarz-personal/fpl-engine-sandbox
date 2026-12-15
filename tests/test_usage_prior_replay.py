import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from research.tools.usage_prior_coverage import empirical_support
from research.tools.usage_prior_replay import evaluate


class UsagePriorReplayTests(unittest.TestCase):
    def test_excludes_missing_starts_and_matches_zero_history(self):
        prior = empirical_support([(0, 0), (1, 80)])
        estimates = {"league_prior": prior, "players": {
            pid: {"position_prior": prior, "prior": prior, "personal_shrunk": prior["estimate"],
                  "all_recent_minutes_zero": pid == 1} for pid in (1, 2, 3)
        }}
        live = {"elements": [
            {"id": 1, "explain": [{}], "stats": {"starts": 0}},
            {"id": 2, "explain": [{}], "stats": {}},
            {"id": 3, "explain": [{}, {}], "stats": {"starts": 0}},
        ]}
        actual = SimpleNamespace(players={1: None, 2: None, 3: None}, minutes={1: 0, 2: 0, 3: 0})
        with patch("research.tools.usage_prior_replay.checked_fixture_outcomes", return_value=actual):
            result = evaluate(None, estimates, {"event": (json.dumps(live), SimpleNamespace(digest="sample"))})
        self.assertEqual(result["all"]["observations"], 1)
        self.assertEqual(result["recent_zero_minutes"]["observations"], 1)
        self.assertEqual(result["all"]["metrics"]["league"]["start"]["brier"], .25)
