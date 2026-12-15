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

    def test_exposure_requires_verified_team_history(self):
        from research.tools.opponent_exposure import centered, exposure_ratio

        baseline, _, scores, *_ = component_forecasts(self.origin, self.captures)
        adjusted, counts = centered(self.origin, baseline, scores, {})
        self.assertEqual(adjusted, baseline)
        self.assertEqual(counts.get("verified_club_opponent_venue_and_receipt_rows", 0), 0)
        self.assertEqual(exposure_ratio(1.25, [1.25] * 5), 1)
        self.assertGreater(exposure_ratio(1.25, [1.0] * 5), 1)
        self.assertLess(exposure_ratio(1.25, [1.0] * 5), 1.25)

    def test_three_way_uses_same_gw14_decisions_for_both_challengers(self):
        from research.tools.opponent_exposure import audit

        report = audit(GW14, SHA14)
        self.assertEqual(report["coverage"]["verified_club_opponent_venue_and_receipt_rows"], 1246)
        self.assertNotEqual(report["forecast_vectors"]["B"], report["forecast_vectors"]["C"])
        policies = report["decisions"]["policies"]
        self.assertEqual(policies["B"], policies["C"])
        self.assertEqual(set(policies["A"]["cross_scores"]), {"A", "B", "C"})

    def test_controlled_adjustments_share_fallback_and_reference(self):
        from research.tools.opponent_exposure import audit, common_adjustments

        baseline, _, scores, *_ = component_forecasts(self.origin, self.captures)
        neutral, centered, _ = common_adjustments(self.origin, baseline, scores, {})
        self.assertEqual(neutral, baseline)
        self.assertEqual(centered, baseline)
        report = audit(GW14, SHA14, controlled=True)
        policies = report["decisions"]["policies"]
        self.assertEqual(policies["B"]["xi"], policies["C"]["xi"])
        self.assertNotEqual(policies["B"]["captain"], policies["C"]["captain"])
        self.assertEqual(policies["C"], policies["D_fd04107"])
        self.assertNotEqual(report["forecast_vectors"]["C"], report["forecast_vectors"]["D_fd04107"])
