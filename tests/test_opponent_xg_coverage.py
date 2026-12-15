import unittest

from fpl_engine.forecast import Fixture
from research.tools.opponent_xg_coverage import team_fixture_totals


class OpponentXGCoverageTests(unittest.TestCase):
    def test_partial_and_ambiguous_team_totals_are_rejected(self):
        fixtures = {11: Fixture(11, 1, 1, 2)}
        observed = {11: {25, 26}}
        xg = {(25, 11): {"expected_goals": .2}, (26, 11): {"expected_goals": .8}}
        squads = {11: {25: {1}, 26: {2}}}
        self.assertEqual(team_fixture_totals(fixtures, observed, xg, squads), {11: {1: .2, 2: .8}})
        squads[11][26].add(1)
        self.assertEqual(team_fixture_totals(fixtures, observed, xg, squads), {})
        squads[11][26].remove(1)
        del xg[26, 11]
        self.assertEqual(team_fixture_totals(fixtures, observed, xg, squads), {})
