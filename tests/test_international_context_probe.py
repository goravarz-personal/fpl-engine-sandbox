from hashlib import sha256
import json
import unittest

from research.tools.international_context_probe import audit


class InternationalContextTests(unittest.TestCase):
    def test_requires_exact_fixture_teams_and_receipt_bytes(self):
        matches = [{"match_id": 1, "match_date": "2024-07-14",
                    "home_team": {"home_team_name": "Spain", "managers": []},
                    "away_team": {"away_team_name": "England", "managers": []}}]
        lineups = [{"team_name": "Spain", "lineup": []},
                   {"team_name": "England", "lineup": []}]
        payloads = {k: json.dumps(v).encode() for k, v in
                    {"matches": matches, "lineups": lineups, "events": []}.items()}
        receipts = {k: {"http": 200, "sha256": sha256(v).hexdigest()} for k, v in payloads.items()}
        self.assertEqual(audit(1, payloads, receipts)["verified_provider_event_pairs"], 0)
        payloads["events"] += b" "
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            audit(1, payloads, receipts)
