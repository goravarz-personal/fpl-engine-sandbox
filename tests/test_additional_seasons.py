import unittest

import pandas as pd

from fpl_engine.additional_seasons import forecast_frames


class AdditionalArchiveTests(unittest.TestCase):
    def test_target_week_entrants_and_outcomes_do_not_enter_origin_features(self):
        fields = {"expected_goals": 0, "expected_assists": 0, "starts": 1,
                  "minutes": 90, "clean_sheets": 0, "saves": 0, "bonus": 0}
        rows = []
        for week, player, points in ((1, 7, 5), (2, 7, 30), (2, 8, 99)):
            deadline = pd.Timestamp(f"2024-10-0{week}T12:00Z")
            rows.append({"id": player, "club": 1, "role": "MID", "price": 50,
                         "week": week, "points": points, "appeared": True,
                         "deadline_proxy": deadline, "label_proxy": deadline + pd.Timedelta(hours=5),
                         **fields})
        frame = forecast_frames(pd.DataFrame(rows))
        self.assertEqual(list(frame.id), [7])
        self.assertEqual(frame.recent5.iloc[0], 5)
        self.assertEqual(frame.points.iloc[0], 30)
