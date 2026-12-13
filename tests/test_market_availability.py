from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import TestCase

from research.tools.market_availability import combine_goals, fit_nomination, unconditional_form


class MarketAvailabilityTests(TestCase):
    def test_nomination_hurdle_needs_complete_registered_and_prior_matches(self):
        kickoff = datetime(2026, 12, 5, tzinfo=timezone.utc)
        row = {"player": 5, "fixture": 12, "complete_sheet": True, "registration_verified": True,
               "registered_at": kickoff - timedelta(days=1), "kickoff": kickoff,
               "available_at": kickoff + timedelta(days=1), "nominated": True, "started": 1, "minutes": 90}
        omitted = row | {"fixture": 13, "nominated": False, "started": 0, "minutes": 0}
        unknown = omitted | {"fixture": 14, "registration_verified": False}
        after = kickoff + timedelta(days=2)
        self.assertIsNone(fit_nomination([row, unknown], row["available_at"]))
        result = fit_nomination([row, omitted, unknown], after)
        self.assertEqual(result["probability_nomination"], .5)
        self.assertEqual(result["probability_appearance"], .5)
        self.assertEqual(result["probability_start"], .5)
        self.assertEqual(result["expected_minutes"], 45)

    def test_availability_form_preserves_fallback_and_scores_absent_cards(self):
        history = [SimpleNamespace(points=6, minutes=90), SimpleNamespace(points=-1, minutes=0)]
        usage = {"probability_zero": .5}
        self.assertEqual(unconditional_form(usage, history, 3), (2.5, "appearance_weighted_form"))
        self.assertEqual(unconditional_form(usage, history, None), (None, "champion_fallback"))
        self.assertEqual(combine_goals(2.5, "MID", usage, [1], .3), 1.5)
        self.assertEqual(combine_goals(2.5, "MID", usage, [1], None), 2.5)

    def test_checked_market_and_decision_attribution_reconcile(self):
        import json
        from pathlib import Path

        artifact = Path("experiments/diagnostics/gw13-14-market-availability.json")
        for origin in json.loads(artifact.read_bytes())["origins"].values():
            plans = origin["policies"]
            reference = plans["recent_five"]["carried_settled"]["points"]
            for name, effect in origin["same_state_attribution"].items():
                self.assertEqual(plans[name]["market_scored"], origin["checked_buyable"])
                if "status" not in effect:
                    self.assertEqual(sum(v for k, v in effect.items() if k.startswith("ordered_")),
                                     plans[name]["carried_settled"]["points"] - reference)

    def test_replay_requires_an_explicit_offline_archive_set(self):
        from research.tools.market_availability import run

        with self.assertRaisesRegex(ValueError, "retained archived origin"):
            run(())

    def test_other_season_cannot_use_2026_27_rules(self):
        from unittest.mock import patch
        from research.tools.market_availability import run

        with (patch("research.tools.market_availability.load_exposure", return_value=([], {}, {}, {})),
              patch("research.tools.market_availability.checked_goals", return_value={}),
              patch("research.tools.market_availability.read_input_archive",
                    return_value=(SimpleNamespace(season="2025-26"), {}))):
            with self.assertRaisesRegex(ValueError, "matching verified season"):
                run((("market", "sha", "checked"),))
