from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from fpl_engine.forecast import Fixture, Observation, Player
from fpl_engine.transfers import SquadState, TransferDecision
from research.tools.midfielder_evidence import _official, _seal_round, prior_states, recent_five, register


class MidfielderEvidenceTests(unittest.TestCase):
    def test_chain_rejects_rewrites_skips_tampering_and_late_sealing(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            t = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
            registration, first = root / "trial", root / "round-18"
            args = dict(season="2026-27", reserved_weeks=(15, 16, 17),
                        opening_week=18, first_deadline=t, now=t - timedelta(days=1))
            digest = register(registration, **args)
            with self.assertRaises(FileExistsError):
                register(registration, **args)
            snapshot = SimpleNamespace(season="2026-27", week=18, deadline=t,
                                       players_captured_at=t - timedelta(hours=1))
            state = SquadState(((1, 50),), 100, 1)
            decision = TransferDecision((), (), state, 0, ((1,),), 1)
            policies = dict.fromkeys(("recent_five", "midfield_opponent"), decision)
            with self.assertRaisesRegex(ValueError, "late"):
                _seal_round(first, registration, digest, snapshot, {}, policies, t)
            frozen = _seal_round(first, registration, digest, snapshot, {}, policies, t - timedelta(minutes=1))
            self.assertEqual(prior_states(registration, digest, 19, (first, frozen)), dict.fromkeys(policies, state))
            with self.assertRaisesRegex(ValueError, "another ownership"):
                prior_states(registration, digest, 20, (first, frozen))
            first.write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                prior_states(registration, digest, 19, (first, frozen))

    def test_opponent_source_requires_exact_public_endpoint(self):
        with self.assertRaisesRegex(ValueError, "exact official"):
            _official({"raw_bootstrap": (b"{}", SimpleNamespace(source="https://example.org/"))},
                      "raw_bootstrap", "bootstrap-static/")

    def test_recent_five_uses_prior_gameweek_totals_and_known_blanks(self):
        t = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        people = (Player(1, 1, "MID", 50), Player(2, 2, "MID", 49))
        history = (Observation(1, "MID", 10, 17, 5, t - timedelta(days=3)),
                   Observation(1, "MID", 11, 17, 7, t - timedelta(days=1)),
                   Observation(1, "MID", 15, 18, 50, t))
        snapshot = SimpleNamespace(week=18, deadline=t, players=people, history=history,
                                   fixtures=(Fixture(13, 18, 1, 3), Fixture(14, 18, 1, 4)))
        self.assertEqual([x.weekly_points for x in recent_five(snapshot)], [(12,), (0.0,)])

    def test_opponent_groups_require_five_verified_fixtures_and_share_fixed_bounds(self):
        from unittest.mock import patch
        import json

        from fpl_engine.official import API
        from research.tools.midfielder_evidence import opponent_ratios

        t = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)

        def receipt(name, payload):
            return (json.dumps(payload).encode(),
                    SimpleNamespace(source=API + name, available_at=t - timedelta(minutes=1)))

        fixtures, history = [], {}
        captures = {"raw_bootstrap": receipt("bootstrap-static/", {
            "events": [{"id": i, "finished": True, "data_checked": True} for i in range(9, 14)]
        })}
        for week in range(9, 14):
            kickoff = t - timedelta(days=7 * (14 - week))
            old = SimpleNamespace(season="2026-27", week=week, deadline=kickoff - timedelta(hours=1),
                                  players=(Player(8, 1, "MID", 50), Player(9, 2, "MID", 50)),
                                  fixtures=(Fixture(week, week, 1, 2, kickoff),))
            history[str(week)] = old, {"raw_bootstrap": receipt("bootstrap-static/", {}),
                                       "raw_fixtures": receipt("fixtures/", [])}
            fixtures.append({"id": week, "finished": True, "event": week, "kickoff_time": kickoff.isoformat(),
                             "team_h": 1, "team_a": 2, "stats": [
                                 {"identifier": "goals_scored", "h": [{"element": 8, "value": 1}], "a": []},
                                 {"identifier": "assists", "h": [], "a": []},
                             ]})
            captures[f"raw_event_{week}"] = receipt(f"event/{week}/live/", {
                "elements": [{"id": p, "explain": [{"fixture": week}]} for p in (8, 9)]
            })
        captures["raw_fixtures"] = receipt("fixtures/", fixtures)
        history["current"] = SimpleNamespace(season="2026-27", week=14, deadline=t), captures
        with patch("research.tools.midfielder_evidence.read_input_archive", side_effect=lambda p, _: history[p]):
            with self.assertRaisesRegex(ValueError, "five-fixture"):
                opponent_ratios("current", "current_digest", [(str(w), str(w)) for w in range(9, 13)])
            ratios, proof = opponent_ratios("current", "current_digest", [(str(w), str(w)) for w in range(9, 14)])
        self.assertEqual(ratios, {(2, True): 1.15, (1, False): .85})
        self.assertEqual(proof["fixture_counts"], {"2:1": 5, "1:0": 5})
