from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import Fixture, Player
from fpl_engine.manager import parse_transcription
from fpl_engine.official import API, SettlementPending
from fpl_engine.snapshots import CaptureEvidence
from research.tools.outfield_decision_sensitivity import fixture_vectors


class AcceptanceTest(unittest.TestCase):
    def test_plain_text_requires_explicit_purchase_and_chip_input(self):
        values = parse_transcription("current_gameweek 14\nbank_tenths 8\nfree_transfers 2\n"
                                     "played_chips none\nplayer 42 65 66\n")
        self.assertEqual(values["purchase_prices"], [(42, 65)])
        self.assertEqual(values["selling_prices"], [(42, 66)])
        self.assertEqual(values["played_chips"], [])
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse_transcription("current_gameweek 14\nplayer 42")
        self.assertNotIn("played_chips", parse_transcription("current_gameweek 14"))

    def test_fixture_vectors_preserve_unsplit_doubles_and_blanks(self):
        when = datetime(2026, 12, 4, tzinfo=timezone.utc)
        snapshot = SimpleNamespace(week=14, covered_weeks=frozenset({14, 15, 16}),
                                   fixtures=(Fixture(1, 14, 1, 2, when), Fixture(2, 14, 3, 1, when),
                                             Fixture(3, 16, 2, 1, when)),
                                   players=(Player(1, 1, "DEF", 50),))
        vector = fixture_vectors(snapshot, {"recent_five": {1: [7, 0, 3, None, None]}})[1]
        self.assertTrue(all(f["points"]["recent_five"] is None for f in vector[0]["fixtures"]))
        self.assertEqual(vector[1], {"week": 15, "fixtures": [], "calendar_covered": True})
        self.assertEqual(vector[2]["fixtures"][0]["points"]["recent_five"], 3)
        self.assertFalse(vector[3]["calendar_covered"])

    def test_native_split_requires_exact_fixture_coverage_and_reconciled_total(self):
        when = datetime(2026, 12, 4, tzinfo=timezone.utc)
        snapshot = SimpleNamespace(week=14, covered_weeks={14},
                                   fixtures=(Fixture(1, 14, 1, 2, when), Fixture(2, 14, 3, 1, when)),
                                   players=(Player(1, 1, "DEF", 50),))
        values = {"outfield": {1: [7, None, None, None, None]}}
        a = {"fixture_id": 1, "week": 14, "total_points": 3.5}
        b = {"fixture_id": 2, "week": 14, "total_points": 3.5}

        def exported(rows):
            slots = fixture_vectors(snapshot, values, native={"outfield": {1: rows}})[1]
            return [row["points"]["outfield"] for row in slots[0]["fixtures"]]

        self.assertEqual(exported([b, a]), [3.5, 3.5])
        for incomplete in ([a], [a, a], [a, dict(b, total_points=2)], [a, dict(b, total_points=float("nan"))]):
            with self.subTest(rows=incomplete):
                self.assertEqual(exported(incomplete), [None, None])

    def test_checked_outcomes_join_full_double_and_verified_blank(self):
        cutoff = datetime(2026, 12, 4, tzinfo=timezone.utc)
        kick = cutoff + timedelta(days=1)
        seen = kick + timedelta(days=3)
        market = (Player(1, 1, "MID", 55), Player(2, 4, "FWD", 50), Player(3, 1, "MID", 45))
        snapshot = SimpleNamespace(week=14, season="2026-27", deadline=cutoff, players=market,
                                   covered_weeks={14}, fixtures=(Fixture(11, 14, 1, 2, kick),
                                                                Fixture(12, 14, 3, 1, kick)))

        def receipt(route, value):
            raw = json.dumps(value).encode()
            return raw, CaptureEvidence(API + route, "sample", sha256(raw).hexdigest(),
                                        seen, seen, "synthetic receipt")

        bootstrap = {"events": [{"id": 1, "deadline_time": "2026-08-15T15:00:00Z"},
                                 {"id": 14, "deadline_time": cutoff.isoformat(),
                                  "finished": True, "data_checked": True}],
                     "elements": [{"id": p.player_id, "team": p.club} for p in market]}
        fixtures = [{"id": f.fixture_id, "event": 14, "team_h": f.home, "team_a": f.away,
                     "kickoff_time": kick.isoformat(), "finished": True} for f in snapshot.fixtures]
        event = {"elements": [{"id": 1, "stats": {"total_points": 4}, "explain": [
            {"fixture": f["id"], "stats": [{"identifier": "minutes", "value": 90, "points": 2}]}
            for f in fixtures]}]}
        receipts = {"bootstrap": receipt("bootstrap-static/", bootstrap),
                    "fixtures": receipt("fixtures/", fixtures), "event": receipt("event/14/live/", event)}
        actual = checked_fixture_outcomes(snapshot, receipts)
        self.assertEqual(actual.minutes, {1: 180, 2: 0})
        self.assertEqual(actual.players[1].points, 4)
        self.assertFalse(actual.players[2].appeared)
        self.assertEqual(actual.excluded[3], "missing_event_row")
        fixtures[0]["kickoff_time"] = (kick + timedelta(hours=1)).isoformat()
        receipts["fixtures"] = receipt("fixtures/", fixtures)
        strict = checked_fixture_outcomes(snapshot, receipts)
        self.assertNotIn(1, strict.players)
        revised = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
        self.assertEqual(revised.players[1].points, 4)
        fixtures[0]["event"] = 15
        receipts["fixtures"] = receipt("fixtures/", fixtures)
        reassigned = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
        self.assertNotIn(1, reassigned.players)
        bootstrap["events"][1]["data_checked"] = False
        receipts["bootstrap"] = receipt("bootstrap-static/", bootstrap)
        with self.assertRaises(SettlementPending):
            checked_fixture_outcomes(snapshot, receipts)

    def test_packet_decisions_report_vice_and_substitutes_on_shared_results(self):
        from fpl_engine.fixture_outcomes import FixtureOutcomes
        from fpl_engine.scoring import Outcome
        from research.tools.settle_full_forecast import score_admitted

        positions = ["GK"] + ["DEF"]*4 + ["MID"]*4 + ["FWD"]*2 + ["GK", "DEF", "MID", "FWD"]
        players = {p: Outcome(role, 0 if p in (1, 2) else 2, p not in (1, 2))
                   for p, role in enumerate(positions, 1)}
        forecasts = {
            "full_vectors": {"a": {str(p): [2] * 5 for p in players}},
            "decisions": {"1": {"hold": {"xi": list(range(1, 12)), "bench": [12, 13, 14, 15],
                                          "captain": 2, "vice": 3, "hits": 0}}},
        }
        result = score_admitted(forecasts, FixtureOutcomes(players, dict.fromkeys(players, 90), {}))
        row = result["decisions"]["hold"]
        self.assertEqual((row["net_points"], row["captain_player"], row["autosub_points"]), (24, 3, 4))
        del players[15]
        result = score_admitted(forecasts, FixtureOutcomes(players, dict.fromkeys(players, 90), {}))
        self.assertEqual(result["decisions"]["hold"]["status"], "incomplete_checked_outcomes")

    def test_replanning_keeps_purchase_basis_and_rollover(self):
        from research.tools.compare_deadline_replans import carry

        base = {"purchase_prices": [(1, 54), (2, 78)], "selling_prices": [(2, 79)],
                "played_chips": [], "free_transfers": 2, "bank_tenths": 2}
        move = {"outgoing": [{"id": 2, "sale": 79}], "incoming": [{"id": 3, "cost": 76}],
                "next_free_transfers": 2, "bank_tenths": 5}
        self.assertEqual(carry(base, move, 15), {
            "purchase_prices": [(1, 54), (3, 76)], "played_chips": [],
            "free_transfers": 2, "bank_tenths": 5, "current_gameweek": 15})
