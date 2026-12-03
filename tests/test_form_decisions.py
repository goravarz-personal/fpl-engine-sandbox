from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.transfers import SQUAD_COUNTS
from research.tools.form_decisions import evaluate_decisions


class FormDecisionTest(unittest.TestCase):
    def test_target_results_cannot_change_squad_formation_or_armbands(self):
        origin = datetime(2026, 2, 1, tzinfo=timezone.utc)
        rows = []
        roles = [role for role, count in SQUAD_COUNTS.items() for _ in range(count)]
        for week in (1, 2, 3, 4, 5, 6, 13):
            for pid, role in enumerate(roles, 1):
                rows.append({"position": role, "element": str(pid), "team": f"team{pid//2}",
                             "fixture": str(week * 100 + pid), "GW": str(week),
                             "kickoff_time": (origin + timedelta(days=7*week)).isoformat(),
                             "expected_goals": "0", "goals_scored": "0", "minutes": "90",
                             "starts": "1", "red_cards": "0", "yellow_cards": "0",
                             "total_points": str(pid % 8)})
        before = evaluate_decisions(rows)["per_origin"][0]["decisions"]
        changed = [r | {"total_points": "20"} if r["GW"] == "13" else r for r in rows]
        after = evaluate_decisions(changed)["per_origin"][0]["decisions"]
        for method, initial in before.items():
            updated = after[method]
            for field in ("xi", "bench", "captain", "vice", "formation"):
                self.assertEqual(initial[field], updated[field])
            self.assertNotEqual(initial["points"], updated["points"])
            self.assertEqual(updated["points"], updated["starting_xi_points"] +
                             updated["bonus_points"] + updated["autosub_points"])
