from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
import unittest

from fpl_engine.input_archive import read_input_archive
from fpl_engine.opponent_components import component_forecasts
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.opponent_components import context_coverage


class OpponentComponentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin, cls.captures = read_input_archive(GW14, SHA14)

    def update_fixtures(self, mutate):
        captures = dict(self.captures)
        payload, receipt = captures["raw_fixtures"]
        rows = json.loads(payload)
        mutate(rows)
        payload = json.dumps(rows).encode()
        captures["raw_fixtures"] = payload, replace(receipt, digest=sha256(payload).hexdigest())
        return captures

    def test_target_scores_cannot_change_forecasts(self):
        def inject(rows):
            for row in rows:
                if row["event"] == self.origin.week:
                    row.update(finished=True, team_h_score=99, team_a_score=99)

        base, challenger, scores, factors, _ = component_forecasts(self.origin, self.captures)
        self.assertNotEqual(base, challenger)
        self.assertEqual(len(scores), 120)
        self.assertEqual(len(factors), 20)
        self.assertEqual(
            (base, challenger, scores, factors),
            component_forecasts(self.origin, self.update_fixtures(inject))[:4],
        )

    def test_late_fixture_receipt_rejected(self):
        captures = dict(self.captures)
        payload, receipt = captures["raw_fixtures"]
        captures["raw_fixtures"] = payload, replace(
            receipt, available_at=self.origin.deadline + timedelta(seconds=1))
        with self.assertRaisesRegex(ValueError, "deadline"):
            component_forecasts(self.origin, captures)

    def test_missing_player_components_fall_back(self):
        history = tuple(replace(row, events=None) for row in self.origin.history)
        base, challenger, *_ = component_forecasts(replace(self.origin, history=history), self.captures)
        self.assertEqual(base, challenger)


    def test_provider_penalties_join_to_official_players(self):
        bootstrap = json.loads(self.captures["raw_bootstrap"][0])
        result = context_coverage(self.origin, bootstrap)
        penalties = result["converted_penalties"]
        self.assertEqual(len(penalties), 12)
        self.assertTrue(all(row["player_id"] is not None for row in penalties))
        self.assertEqual(sorted(row["rank_at_later_bootstrap"] for row in penalties), [1] * 11 + [2])

    def test_attribution_reconciles_cross_scores_and_free_transfer_rollover(self):
        from research.tools.opponent_attribution import run

        report = run()
        policies = report["decisions"]["policies"]
        for cell in report["comparisons"]:
            if cell["assumed_absent"]:
                continue
            model = cell["scoring_model"]
            a = policies["recent_five"]
            b = policies["opponent_components"]
            parts = cell["opponent_minus_recent"]
            self.assertAlmostEqual(
                sum(entry["total_free_policy_difference"] for entry in parts.values()),
                b["free_allowed"]["projected_net_without_fallback"][model]
                - a["free_allowed"]["projected_net_without_fallback"][model],
            )
            self.assertEqual(parts["bench"]["total_free_policy_difference"], 0)
            self.assertEqual(parts["vice"]["total_free_policy_difference"], 0)
            for options in (a, b):
                self.assertEqual(options["hold"]["next_free_transfers"], 2)
                self.assertEqual(options["free_allowed"]["next_free_transfers"], 1)
