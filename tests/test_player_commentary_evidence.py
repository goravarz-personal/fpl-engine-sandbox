from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import unittest

from research.tools.player_commentary_evidence import endpoint, summarize, verify_pages


class CommentaryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.kickoff = datetime(2026, 12, 5, 15, tzinfo=timezone.utc)
        self.received = self.kickoff + timedelta(days=3)

    def page(self, data, next_cursor=None, previous_cursor=None):
        payload = json.dumps({"data": data, "pagination": {"_next": next_cursor}}).encode()
        return payload, {"source": endpoint(25, previous_cursor), "sha256": sha256(payload).hexdigest(),
                         "received_at": self.received.isoformat()}

    def test_strict_deadline_and_complete_cursor_chain(self):
        first = self.page([{"id": 1}], "cursor")
        second = self.page([{"id": 2}], previous_cursor="cursor")
        rows, received = verify_pages(25, [first, second], self.kickoff)
        self.assertEqual(rows, [{"id": 1}, {"id": 2}])
        self.assertEqual(received, self.received)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            verify_pages(25, [first], self.kickoff)
        with self.assertRaisesRegex(ValueError, "did not predate"):
            verify_pages(25, [first, second], self.kickoff, self.received)

    def test_saved_attempt_assister_is_never_inferred_to_be_keeper(self):
        match = {"homeTeam": {"id": 1, "name": "Home", "score": 0},
                 "awayTeam": {"id": 2, "name": "Away", "score": 0},
                 "kickoffTimezoneString": "Europe/London"}
        lineups = {}
        for side, team, players in (("home", 1, [("9", "Shot", "Forward"), ("8", "Provider", "Midfielder")]),
                                    ("away", 2, [("1", "Save", "Goalkeeper")])):
            lineups[f"{side}_team"] = {"teamId": team, "players": [
                {"id": pid, "firstName": "Named", "lastName": name, "position": role}
                for pid, name, role in players
            ]}
        rows = [
            {"type": "attempt saved", "player1": "9", "player2": "8", "team1": "1",
             "timestamp": "2026-12-05 15:30:00",
             "comment": "Attempt saved by Named Save (Away). Assisted by Named Provider following a corner."},
            {"type": "corner", "player1": "1", "team1": "2", "timestamp": "2026-12-05 15:31:00",
             "comment": "Corner, Home. Conceded by Named Save."},
            {"type": "end 14", "timestamp": "2026-12-05 16:55:00", "comment": "Match ends, Home 0, Away 0."},
        ]
        saved = summarize(rows, lineups, match, self.kickoff, self.received,
                          {"home": {"shots": 1, "shots_on_target": 1}, "away": {"shots": 0, "shots_on_target": 0}})
        self.assertEqual(saved["provider_chance_creators"], {"8": 1})
        self.assertEqual(saved["text_verified_shooter_keeper_pairs"][0]["keeper"], "1")
        self.assertEqual([row["role"] for row in saved["named_set_piece_context"]], ["described_creator_after_set_piece"])
        self.assertTrue(saved["teams"]["home"]["attempts_reconciled"])

    def test_smaller_pages_retain_one_verified_cursor_chain(self):
        first, first_receipt = self.page([{"id": 1}], "cursor")
        second, second_receipt = self.page([{"id": 2}], previous_cursor="cursor")
        one = first, first_receipt | {"source": endpoint(25, None, 50), "limit": 50}
        two = second, second_receipt | {"source": endpoint(25, "cursor", 50), "limit": 50}
        self.assertEqual(verify_pages(25, [one, two], self.kickoff)[0], [{"id": 1}, {"id": 2}])
        with self.assertRaisesRegex(ValueError, "changed page size"):
            verify_pages(25, [one, (second, second_receipt)], self.kickoff)
