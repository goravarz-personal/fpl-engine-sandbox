"""Private GW14 score readiness without real squad or forecast data."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import unittest

from fpl_engine.scoring import Outcome
from research.tools.gw14_private_audit import ROOT, audit, private_path
from research.tools.gw14_transfer_attribution import score_breakdown


class GW14AuditTests(unittest.TestCase):
    def setUp(self):
        roles = ["GK", "DEF", "DEF", "DEF", "MID", "MID", "MID", "MID",
                 "FWD", "FWD", "FWD", "GK", "DEF", "DEF", "MID"]
        self.outcomes = {pid: Outcome(role, 2, True) for pid, role in enumerate(roles, 1)}
        self.outcomes[1] = Outcome("GK", 0, False)
        self.outcomes[12] = Outcome("GK", 6, True)
        self.outcomes[5] = Outcome("MID", 0, False)
        self.outcomes[6] = Outcome("MID", 8, True)
        self.outcomes[15] = Outcome("MID", 4, True)
        self.actual = {
            "season": "2026-27", "week": 14, "deadline": "2026-12-05T11:00:00+00:00",
            "starters": list(range(1, 12)), "bench": list(range(12, 16)),
            "captain": 5, "vice": 6, "chip": None, "hit_points": 0,
            "initial_state_sha256": "a" * 64, "incoming": [], "outgoing": [],
            "official_net_points": 40,
        }
        self.snapshot = SimpleNamespace(season=self.actual["season"], week=self.actual["week"],
                                        deadline=datetime.fromisoformat(self.actual["deadline"]))

    def test_attribution_reconciles_xi_autosubs_vice_and_hits(self):
        plan = {"xi": self.actual["starters"], "bench": self.actual["bench"],
                "captain": 5, "vice": 6, "hits": 4}
        breakdown = score_breakdown(plan, self.outcomes)
        self.assertEqual({k: breakdown[k] for k in ("starting_xi", "autosub", "captain", "hits", "net")},
                         {"starting_xi": 24, "autosub": 8, "captain": 8, "hits": -4, "net": 36})
        self.assertEqual(breakdown["scoring_captain"], 6)

    def test_private_audit_checks_official_total_and_requires_a_matched_frozen_wildcard(self):
        actual = audit(self.actual, self.snapshot, self.outcomes)
        self.assertEqual(actual["actual"]["points"], 40)
        self.assertEqual(actual["wildcard_status"], "missing_original_same_resource_frozen_wildcard")
        self.assertNotIn("wildcard_minus_actual", actual)
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            audit(self.actual | {"official_net_points": 99}, self.snapshot, self.outcomes)

        wildcard = self.actual | {"schema": 1, "hypothetical_draft": False, "chip": "wildcard",
                                  "frozen_at": "2026-12-05T10:30:00+00:00", "input_digests": ["b" * 64]}
        result = audit(self.actual, self.snapshot, self.outcomes,
                       wildcard=wildcard, input_digests={"b" * 64})
        self.assertEqual(result["wildcard_minus_actual"], 0)
        with self.assertRaisesRegex(ValueError, "same documented"):
            audit(self.actual, self.snapshot, self.outcomes,
                  wildcard=wildcard | {"initial_state_sha256": "c" * 64}, input_digests={"b" * 64})
        with self.assertRaisesRegex(ValueError, "deadline-bound"):
            audit(self.actual, self.snapshot, self.outcomes,
                  wildcard=wildcard | {"frozen_at": self.actual["deadline"]}, input_digests={"b" * 64})
        with self.assertRaisesRegex(ValueError, "deadline-bound"):
            audit(self.actual, self.snapshot, self.outcomes, wildcard=wildcard, input_digests={"c" * 64})

    def test_private_paths_cannot_resolve_inside_the_repo(self):
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            private_path(ROOT / "would-be-private.json")
        self.assertEqual(private_path(Path("/tmp/would-be-private.json")), Path("/tmp/would-be-private.json"))
