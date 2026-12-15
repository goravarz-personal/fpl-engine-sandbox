from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
import unittest

from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.usage_inputs import official_usage_labels
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.workload_usage import admitted_short_turnarounds, usage_vectors


class WorkloadUsageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin, cls.labels = official_usage_labels(GW14, SHA14)

    def test_requires_receipt_before_original_target_deadline(self):
        origin = self.origin
        fixture = next(row for row in origin.fixtures if row.week == origin.week)
        played = fixture.kickoff_at - timedelta(hours=48)
        captured = origin.deadline - timedelta(hours=1)
        payload = json.dumps({"season": origin.season, "appearances": [{
            "target_fixture_id": fixture.fixture_id, "target_club": fixture.home,
            "player_id": 999, "provider_player_id": "synthetic-player", "prior_fixture_id": "synthetic-match",
            "prior_kickoff": played.isoformat(), "competition": "europe", "minutes": 80,
        }]}).encode()
        evidence = CaptureEvidence("synthetic source", "rev", sha256(payload).hexdigest(),
                                   captured, captured, "unit-test only")
        deadlines = {origin.week: origin.deadline}
        key = 999, fixture.fixture_id, fixture.home
        self.assertEqual(admitted_short_turnarounds(origin, [(payload, evidence)], deadlines), {key})
        self.assertEqual(admitted_short_turnarounds(origin, [(payload, evidence)],
                                                   {origin.week: captured}), set())
        late = replace(evidence, available_at=origin.deadline)
        with self.assertRaisesRegex(ValueError, "deadline"):
            admitted_short_turnarounds(origin, [(payload, late)], deadlines)

    def test_unknown_and_sparse_workload_use_recent_baseline(self):
        for row in usage_vectors(self.origin, self.labels):
            self.assertFalse(row["workload_used"])
            self.assertEqual(row["forecasts"]["C"], row["forecasts"]["D"])

    def test_workload_requires_five_role_labels_and_known_target(self):
        target = usage_vectors(self.origin, self.labels)[0]
        players = {p.player_id: p for p in self.origin.players}
        player = players[target["player_id"]]
        historical = [(row.player_id, row.fixture_id, players[row.player_id].club)
                      for row in self.labels if players[row.player_id].position == player.position
                      and row.starts][:5]
        target_key = player.player_id, target["fixture_id"], player.club
        sparse = usage_vectors(self.origin, self.labels, set(historical[:4]) | {target_key})
        self.assertFalse(any(row["workload_used"] for row in sparse))
        enough = usage_vectors(self.origin, self.labels, set(historical) | {target_key})
        self.assertEqual([(row["player_id"], row["fixture_id"]) for row in enough if row["workload_used"]],
                         [target_key[:2]])
