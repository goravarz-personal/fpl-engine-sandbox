from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from types import SimpleNamespace
from unittest import TestCase

from fpl_engine.forecast import Fixture, Player
from fpl_engine.snapshots import CaptureEvidence
from research.tools.tactical_channel import fit_channel
from research.tools.tactical_channel_inputs import adjusted_points, fit_origin


BASE = datetime(2026, 8, 1, tzinfo=timezone.utc)


def receipt(body, day):
    raw = json.dumps(body).encode()
    received = BASE + timedelta(days=day)
    return raw, CaptureEvidence("test", "1", sha256(raw).hexdigest(), received, received, "test")


class TacticalInputsTests(TestCase):
    def setUp(self):
        self.fixtures = tuple(
            Fixture(i, i, 1, 2, BASE + timedelta(days=i), i < 5) for i in range(1, 6)
        )
        self.snapshot = SimpleNamespace(season="test", week=5, fixtures=self.fixtures,
                                        deadline=BASE + timedelta(days=4, hours=12))

    def evidence(self, fixture_id, *, home=1, day=None):
        fixture = self.fixtures[fixture_id - 1]
        row = {"fixture_id": fixture_id, "kickoff_at": fixture.kickoff_at.isoformat(),
               "home": home, "away": 2, "checked": True,
               "home_possession": 60, "away_possession": 40}
        return receipt({"season": "test", "possession": [row]}, day or fixture_id + 1)

    def test_as_of_profiles_are_order_independent_and_sparse_data_falls_back(self):
        first, second = self.evidence(1), self.evidence(2)
        args = (self.snapshot, [first, second], [], None)
        fits, profiles, counts = fit_origin(*args)
        self.assertEqual((fits, counts), ({}, {}))
        self.assertEqual(profiles, {5: {1: 60, 2: 40}})
        self.assertEqual(fit_origin(self.snapshot, [second, first], [], None),
                         (fits, profiles, counts))
        self.assertIsNone(fit_origin(self.snapshot, [first], [], None)[1][5][1])
        self.assertEqual(adjusted_points(Player(3, 1, "MID", 50), 5, 4, 2, fits, profiles), 4)

    def test_late_and_mismatched_receipts_fail(self):
        for evidence in (self.evidence(1, day=5), self.evidence(1, home=8),
                         self.evidence(1, day=1)):
            with self.assertRaises(ValueError):
                fit_origin(self.snapshot, [evidence], [], None)

    def test_historical_components_cannot_use_later_received_profiles(self):
        components = []
        for fixture in self.fixtures[:4]:
            components.append(receipt({"season": "test", "components": [
                {"fixture_id": fixture.fixture_id, "kickoff_at": fixture.kickoff_at.isoformat(),
                 "home": 1, "away": 2, "checked": True, "club": 1, "position": "MID",
                 "player_id": 3, "attacking_points": 5}]}, fixture.week + .1))
        cutoffs = receipt({"season": "test", "deadlines": {
            str(i): (BASE + timedelta(days=i - .2)).isoformat() for i in range(1, 5)}}, 4.2)
        first = self.evidence(1, day=2)
        for second_day, expected in ((3, {"MID": 1}), (4, {})):
            _, _, counts = fit_origin(self.snapshot, [first, self.evidence(2, day=second_day)],
                                      components, cutoffs)
            self.assertEqual(counts, expected)
        fit = fit_channel([(40, -1), (60, 1)] * 50)
        self.assertGreater(adjusted_points(Player(3, 1, "MID", 50), 5, 4, 2,
                                          {"MID": fit}, {5: {1: 60}}), 4)
