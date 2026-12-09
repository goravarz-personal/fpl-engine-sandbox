from unittest import TestCase

from research.tools.player_signal_ablation import features, project, train


class PlayerSignalAblationTests(TestCase):
    def test_incomplete_history_or_events_keep_champion(self):
        row = {"total_points": "4", "minutes": "60", "starts": "1",
               "expected_goals": ".2", "expected_assists": ".1"}
        history = {week: [row.copy()] for week in range(12)}
        self.assertEqual(features(history)[1][:5], (0, 0, 60, 1, 1))
        history[11][0]["expected_assists"] = ""
        baseline, signal = features(history)
        self.assertEqual(set(project(baseline, signal, {}).values()), {4})
        self.assertIsNone(signal)

    def test_signals_are_isolated_by_arm(self):
        training = [((0, 0, float(i % 2), 0, 0, 0, 0), float(i % 2))
                    for i in range(100)]
        models = train(training)
        one = project(4, training[0][0], models)
        two = project(4, training[1][0], models)
        for unchanged in ("recent_five", "form", "events"):
            self.assertEqual(one[unchanged], two[unchanged])
        self.assertGreater(two["minutes"], one["minutes"])
