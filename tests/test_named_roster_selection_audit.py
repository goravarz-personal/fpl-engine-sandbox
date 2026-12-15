from unittest import TestCase

from fpl_engine.scoring import Outcome
from research.tools.named_roster_selection_audit import comparison


class NamedRosterSelectionAuditTests(TestCase):
    def test_absent_labels_stay_outside_the_checked_populations(self):
        market = {1: "FWD", 2: "FWD", 3: "DEF"}
        settled = {1: Outcome("FWD", 7, True), 2: Outcome("FWD", 0, False),
                   4: Outcome("DEF", 8, True)}
        result = comparison(market, {1, 3, 4}, settled)
        self.assertEqual(result["checked_buyable_players"], 2)
        self.assertEqual(result["checked_named_buyable_players"], 1)
        cohort = result["within_checked_market"]["all"]
        self.assertEqual(cohort["named"]["seven_plus"], 1)
        self.assertEqual(cohort["not_named_in_reconciled_sample"]["nonappearances"], 1)
