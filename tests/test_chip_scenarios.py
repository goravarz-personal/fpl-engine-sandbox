import unittest
from types import SimpleNamespace
from datetime import datetime, timezone

from fpl_engine.chip_scenarios import compare
from fpl_engine.tenure_evidence import observed_spells


class ScenarioResearchTests(unittest.TestCase):
    def test_free_hit_reverts_and_waiting_can_improve_triple_captain(self):
        rows = {(item["scenario"], item["chip"], item["policy"]): item
                for item in compare()["results"]}
        self.assertEqual(len(rows), 36)
        hit = rows["later_double", "free_hit", "now"]
        self.assertFalse(hit["weeks"][0]["owned_target"])
        self.assertGreater(rows["later_double", "triple_captain", "defer"]["net"],
                           rows["later_double", "triple_captain", "now"]["net"])

    def test_observation_bounds_do_not_imply_appointment_times(self):
        def report(day, who):
            date = datetime(2026, 11, day, tzinfo=timezone.utc)
            return SimpleNamespace(club=1, fixture_id=day, manager=who, formation="4-4-2",
                                   kickoff=date, published_at=date)
        result = observed_spells([report(5, "A"), report(8, "A"), report(18, "B")])
        spells = result[0]["observed_spells"]
        self.assertEqual(len(spells), 2)
        self.assertIn("-08T", spells[0]["last_observed_match"])
        self.assertIn("-18T", spells[1]["first_observed_match"])
        self.assertNotIn("appointment", spells[1])
