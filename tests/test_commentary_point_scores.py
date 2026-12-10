import json
import unittest
from datetime import UTC, datetime, timedelta

from research.tools.commentary_point_scores import (
    WEIGHTS_2026_27, checked_components, compare, positive_and_named_rows, replay, rules,
)


def element(pid, minutes, starts, goals, clean, entries):
    return {
        "id": pid,
        "stats": {"minutes": minutes, "starts": starts, "goals_scored": goals,
                  "clean_sheets": clean, "total_points": sum(points for _, _, points in entries)},
        "explain": [{"fixture": 41, "stats": [
            {"identifier": name, "value": value, "points": points}
            for name, value, points in entries
        ]}],
    }


class CommentaryPointScoresTests(unittest.TestCase):
    def test_official_points_components_and_unavailable_rules(self):
        scorer = element(1, 90, 1, 1, 1, [
            ("minutes", 90, 2), ("goals_scored", 1, 10), ("clean_sheets", 1, 4), ("bonus", 3, 3),
        ])
        wrong_weights = element(2, 90, 1, 1, 1, [
            ("minutes", 90, 2), ("goals_scored", 1, 4), ("clean_sheets", 1, 4),
        ])
        rows = checked_components(json.dumps({"elements": [scorer, wrong_weights]}), {1, 2},
                                  {1: 1, 2: 1}, WEIGHTS_2026_27)
        self.assertEqual(set(rows), {(41, 1)})
        self.assertEqual((rows[41, 1]["component"], rows[41, 1]["residual"]), (16, 3))
        with self.assertRaisesRegex(ValueError, "No verified"):
            rules("2022-23")

    def test_only_named_explicit_zero_minutes_admitted(self):
        truth = {
            (41, 1): {"minutes": 90, "starts": 1, "goals": 1},
            (41, 2): {"minutes": 0, "starts": 0, "goals": 0},
            (41, 3): {"minutes": 0, "starts": 0, "goals": 0},
        }
        played = dict(week=1, fixture=41, club=1, kickoff=None, available_at=None,
                      player=1, minutes=90, starts=1, on_target=2)
        lineup = {"players": [{"id": pid, "position": role} for pid, role in [
            (1, "Forward"), (2, "Substitute"), (4, "Substitute")
        ]]}
        rows = positive_and_named_rows([played], lineup, {str(n): n for n in range(1, 5)}, truth)
        self.assertEqual({row["player"]: row["shot_support"] for row in rows}, {1: True, 2: False})

    def test_prior_only_nonappearance_and_actual_receipt_gate(self):
        day = datetime(2026, 9, 1, tzinfo=UTC)
        deadlines = {1: day - timedelta(hours=1), 2: day + timedelta(days=7)}

        def row(pid, minutes, goals, week=1):
            return dict(player=pid, minutes=minutes, goals=goals, clean=int(minutes >= 60),
                        fpl_type=3, role="Midfielder", shot_support=minutes > 0, on_target=goals,
                        points=3, component=3, residual=0, week=week, fixture=week,
                        kickoff=deadlines[week] + timedelta(hours=1), available_at=deadlines[2])

        prior = [row(1, 75, 1), row(2, 90, 1), row(3, 0, 0)]
        forecast = compare(prior, 1, WEIGHTS_2026_27)
        self.assertEqual(forecast["nonappearance_probability"], 0.375)
        self.assertLess(forecast["expected_minutes"], 75)
        a = replay(prior + [row(1, 90, 0, 2)], deadlines, WEIGHTS_2026_27, strict=False)
        b = replay(prior + [row(1, 90, 3, 2)], deadlines, WEIGHTS_2026_27, strict=False)
        self.assertEqual(a, b)
        strict = replay(prior + [row(1, 90, 0, 2)], deadlines, WEIGHTS_2026_27, strict=True)
        self.assertEqual(a["all"]["comparisons"], 1)
        self.assertEqual(strict["all"]["comparisons"], 0)
