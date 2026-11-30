from pathlib import Path
import unittest
from unittest.mock import patch

import pandas as pd

from fpl_engine.research import EVENTS, EVENT_TARGETS, M9, dataset


class ResearchLeakageTests(unittest.TestCase):
    def test_target_outcomes_do_not_enter_features_or_candidate_membership(self):
        def fixture(week, xg):
            return pd.DataFrame([{
                "home_team": 1, "away_team": 2, "kickoff": pd.Timestamp(f"2026-12-0{week}T17:00Z"),
                "home_expected_goals_xg": xg, "away_expected_goals_xg": 0.4,
            }])

        def player(player_id, points):
            row = {"id": player_id, "team_code": 1, "position": "Midfielder", "now_cost": 5,
                   "event_points": points, "minutes": 90, "starts": 1, "yellow_cards": 0, "red_cards": 0}
            row.update(dict.fromkeys((*EVENTS, *EVENT_TARGETS), 1))
            return row

        deadlines = pd.DataFrame({"id": [1, 2], "deadline_time": ["2026-12-01T12:00Z", "2026-12-02T12:00Z"],
                                  "data_checked": [True, True], "finished": [True, True]})

        def build(points, xg):
            with patch("fpl_engine.research.SEASONS", {"fixture": 2}), \
                 patch("fpl_engine.research.pd.read_csv", return_value=deadlines), \
                 patch("fpl_engine.research.frames", side_effect=[
                     (pd.DataFrame([player(7, 4)]), fixture(1, 1.2)),
                     (pd.DataFrame([player(7, points), player(8, 99)]), fixture(2, xg)),
                 ]):
                return dataset(Path("."))

        ordinary, mutated = build(6, 0.5), build(50, 12)
        self.assertEqual(list(mutated.id), [7])
        pd.testing.assert_frame_equal(ordinary[M9], mutated[M9])
        self.assertEqual(mutated.points.iloc[0], 50)
        self.assertEqual(mutated.own_xg.iloc[0], 1.2)
