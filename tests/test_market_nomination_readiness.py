from unittest import TestCase

from research.tools.market_nomination_readiness import full_sheet


class MarketNominationReadinessTests(TestCase):
    def test_omission_denominator_requires_full_distinct_roster(self):
        lineup = {"players": [{"id": n, "position": "Outfield" if n < 11 else "Substitute"}
                              for n in range(20)],
                  "formation": {"lineup": [list(range(11))]}}
        rated, starters = full_sheet(lineup)
        self.assertEqual((len(rated), len(starters)), (20, 11))
        self.assertIsNone(full_sheet(lineup | {"players": lineup["players"][:-1]}))
        self.assertIsNone(full_sheet(lineup | {"formation": {"lineup": [list(range(10)) + [13]]}}))
