from datetime import datetime
from hashlib import sha256
import json
import unittest

from research.tools.official_team_shots import API, admit, metrics, run


class OfficialTeamShotsTest(unittest.TestCase):
    def setUp(self):
        self.match = {
            "matchId": 1111, "period": "FullTime",
            "kickoff": "2026-11-29 16:30:00", "kickoffTimezoneString": "Europe/London",
            "homeTeam": {"id": "3", "score": 1},
            "awayTeam": {"id": "43", "score": 0},
        }
        self.stats = [
            {"side": "Home", "teamId": "3",
             "stats": {"goals": 1.0, "totalScoringAtt": 9.0, "ontargetScoringAtt": 3.0, "expectedGoals": .75}},
            {"side": "Away", "teamId": "43",
             "stats": {"goals": 0.0, "totalScoringAtt": 6.0, "expectedGoals": 1.21}},
        ]
        self.body = json.dumps(self.stats).encode()
        self.receipt = {
            "url": f"{API}/v3/matches/1111/stats", "http_status": 200,
            "provider_match_code": 1111, "received_at": "2026-12-08T04:55:00+00:00",
            "bytes": len(self.body), "sha256": sha256(self.body).hexdigest(),
        }

    def test_identity_and_receipt_gate(self):
        deadline = datetime.fromisoformat("2026-12-08T05:00:00+00:00")
        result = admit(self.body, self.receipt, self.match, deadline=deadline)
        self.assertEqual(result["teams"]["home"]["shots_on_target"], 3)
        self.assertNotIn("shots_on_target", result["teams"]["away"])
        self.assertEqual(result["available_at"], self.receipt["received_at"])
        with self.assertRaisesRegex(ValueError, "does not predate deadline"):
            admit(self.body, self.receipt, self.match, deadline=datetime.fromisoformat(self.receipt["received_at"]))
        with self.assertRaisesRegex(ValueError, "archived provider fixture"):
            admit(self.body, self.receipt, self.match | {"matchId": 1112})
        with self.assertRaisesRegex(ValueError, "completed prior fixture"):
            admit(self.body, self.receipt, self.match | {"period": "FirstHalf"})

    def test_swapped_team_and_inconsistent_counts_are_rejected(self):
        home, away = self.stats
        with self.assertRaisesRegex(ValueError, "team identity"):
            metrics([home | {"teamId": "43"}, away], self.match)
        with self.assertRaisesRegex(ValueError, "exceed total"):
            metrics([home | {"stats": home["stats"] | {"ontargetScoringAtt": 10}}, away], self.match)

    def test_separate_retained_gw8_batch_preserves_no_lookahead(self):
        retrospective = run(batch="gw8")
        self.assertEqual(len(retrospective["fixtures"]), 10)
        self.assertEqual(retrospective["rejected"], {})
        deadline = datetime.fromisoformat("2026-12-05T11:00:00+00:00")
        earlier = run(batch="gw8", deadline=deadline)
        self.assertEqual(earlier["fixtures"], {})
        self.assertEqual(len(earlier["rejected"]), 10)
