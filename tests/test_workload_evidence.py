from datetime import datetime, timezone
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Fixture, Player
from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.workload_evidence import workload_features


class WorkloadEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = SimpleNamespace(
            season="2026-27", week=18, deadline=datetime(2026, 12, 26, 12, tzinfo=timezone.utc),
            fixtures=(Fixture(99, 18, 7, 9, datetime(2026, 12, 26, 15, tzinfo=timezone.utc)),),
            players=(Player(10, 7, "MID", 50), Player(11, 7, "MID", 55)),
        )
        self.fixtures = [
            {"provider": "cup", "fixture_id": "A", "kickoff_at": "2026-12-24T14:00:00+00:00",
             "finished_at": "2026-12-24T16:00:00+00:00", "home_team_id": "X", "away_team_id": "Y",
             "status": "finished", "competition": "domestic_cup"},
        ]
        self.appearances = [{"provider": "cup", "fixture_id": "A", "player_id": "p", "team_id": "X", "minutes": 75}]
        self.bindings = [{"provider": "cup", "player_id": "p", "provider_team_id": "X", "fpl_id": 10,
                          "effective_from": "2026-11-01T00:00:00+00:00", "identity_reference": "official test record"}]
        self.available = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)

    def receipt(self, member, rows, stamp=None):
        encoded = json.dumps({"season": self.snapshot.season, member: rows}).encode()
        issued = stamp or self.available
        return encoded, CaptureEvidence(member, "test-v1", sha256(encoded).hexdigest(), issued, issued, "synthetic")

    def features(self, fixtures=None, appearances=None, bindings=None, stamps=None):
        return workload_features(
            self.snapshot,
            self.receipt("fixtures", self.fixtures if fixtures is None else fixtures, stamps),
            self.receipt("appearances", self.appearances if appearances is None else appearances, stamps),
            self.receipt("bindings", self.bindings if bindings is None else bindings, stamps),
        )

    def test_positive_usage_uses_final_whistle_and_omits_unknown_players(self):
        self.assertEqual(self.features(), {(10, 99, 7): {
            "hours_since_last_finish": 47,
            "hours_since_last_kickoff": 49,
            "observed_minutes_7d": 75,
            "observed_matches_7d": 1,
            "observed_competitions_7d": ["domestic_cup"],
        }})
        self.assertEqual(self.features(bindings=[]), {})

    def test_rejects_late_digest_mismatch_and_ambiguous_identity(self):
        with self.assertRaisesRegex(ValueError, "deadline"):
            self.features(stamps=self.snapshot.deadline)
        ambiguous = self.bindings + [dict(self.bindings[0], effective_from="2026-10-30T00:00:00+00:00")]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.features(bindings=ambiguous)
        payload, evidence = self.receipt("appearances", self.appearances)
        with self.assertRaisesRegex(ValueError, "digest"):
            workload_features(self.snapshot, self.receipt("fixtures", self.fixtures), (payload + b" ", evidence),
                              self.receipt("bindings", self.bindings))

    def test_rejects_wrong_team_nonfinal_fixture_and_duplicate_appearances(self):
        with self.assertRaisesRegex(ValueError, "disagrees"):
            self.features(appearances=[dict(self.appearances[0], team_id="Y")])
        with self.assertRaisesRegex(ValueError, "Invalid completed"):
            self.features(fixtures=[dict(self.fixtures[0], status="live")])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.features(appearances=self.appearances * 2)

    def test_prior_matches_can_extend_a_seven_day_lower_bound(self):
        previous = dict(self.fixtures[0], fixture_id="B", competition="europe",
                        kickoff_at="2026-12-21T18:00:00+00:00", finished_at="2026-12-21T20:00:00+00:00")
        appearances = self.appearances + [dict(self.appearances[0], fixture_id="B", minutes=90)]
        features = self.features(fixtures=[*self.fixtures, previous], appearances=appearances)[10, 99, 7]
        self.assertEqual(features["observed_minutes_7d"], 165)
        self.assertEqual(features["observed_competitions_7d"], ["domestic_cup", "europe"])
        self.assertEqual(features["hours_since_last_finish"], 47)

    def test_concurrent_club_and_national_bindings_must_identify_same_player(self):
        national = dict(self.bindings[0], provider_team_id="N")
        self.assertEqual(self.features(bindings=[*self.bindings, national]), self.features())
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.features(bindings=[*self.bindings, dict(national, fpl_id=11)])

    def test_strict_receipts_produce_the_existing_usage_feature_key(self):
        from research.tools.workload_usage import strict_short_turnarounds

        origin = (self.snapshot, self.receipt("fixtures", self.fixtures),
                  self.receipt("appearances", self.appearances), self.receipt("bindings", self.bindings))
        self.assertEqual(strict_short_turnarounds([origin]), {(10, 99, 7)})
        with self.assertRaisesRegex(ValueError, "Duplicate workload origin"):
            strict_short_turnarounds([origin, origin])
