from datetime import datetime, timedelta, timezone
from importlib.util import find_spec
import math
import unittest

from threadpoolctl import threadpool_limits

from fpl_engine.models import EventRow, position_predictions


class ModelTests(unittest.TestCase):
    def test_position_models_use_only_available_labels(self):
        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        first = deadline - timedelta(days=7)
        early = first - timedelta(days=1)
        scored = first + timedelta(days=2)
        rows = (
            EventRow("GK", (1,), early, first, scored, {"saves": 3.0}),
            EventRow("GK", (2,), early, first, scored, {"saves": 5.0}),
            EventRow("DEF", (1,), early, first, scored, {"saves": 90.0}),
            EventRow("GK", (2,), early, first, deadline, {"saves": 90.0}),
        )
        with threadpool_limits(limits=1):
            predictions = position_predictions(
                rows, position="GK", features=(1,), feature_available_at=scored,
                deadline=deadline, targets=("saves",),
            )
        self.assertEqual(predictions, {"mean": {"saves": 4.0},
                                       "hist_gradient_boosting": {"saves": 4.0}})

    def test_ensemble_training_excludes_unsettled_labels(self):
        from fpl_engine.models import ValidationPrediction, calibrate_weights

        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        week = deadline - timedelta(days=7)
        early = week - timedelta(hours=1)
        settled = week + timedelta(days=2)
        rows = (
            ValidationPrediction(week, early, settled, {"good": 5, "bad": 1}, 5),
            ValidationPrediction(week, early, deadline, {"good": 5, "bad": 1}, 1),
        )
        result = calibrate_weights(rows, deadline)
        self.assertAlmostEqual(result["good"], 1)
        self.assertAlmostEqual(result["bad"], 0)


    @unittest.skipUnless(all(find_spec(name) for name in ("lightgbm", "catboost")),
                         "install requirements-models.txt for optional model smoke tests")
    def test_optional_estimators_fit_and_predict_finite_values(self):
        deadline = datetime(2026, 11, 27, tzinfo=timezone.utc)
        week = deadline - timedelta(days=7)
        early = week - timedelta(hours=1)
        scored = week + timedelta(days=2)
        rows = tuple(EventRow("GK", (float(i),), early, week, scored, {"saves": float(i % 7)})
                     for i in range(50))
        with threadpool_limits(limits=1):
            result = position_predictions(
                rows, position="GK", features=(12,), feature_available_at=scored,
                deadline=deadline, targets=("saves",), models=("lightgbm", "catboost"),
            )
        self.assertEqual(set(result), {"lightgbm", "catboost"})
        self.assertTrue(all(math.isfinite(result[name]["saves"]) for name in result))

    def test_ablation_uses_identical_holdout_and_excludes_late_training_labels(self):
        from fpl_engine.models import AblationScore, evaluate_ablations

        cutoff = datetime(2026, 11, 20, tzinfo=timezone.utc)
        early = cutoff - timedelta(days=7)
        future = cutoff + timedelta(days=7)
        rows = (
            EventRow("GK", (1, 2), early - timedelta(days=1), early, early + timedelta(days=1),
                     {"saves": 4}),
            EventRow("GK", (1, 2), early - timedelta(days=1), early, cutoff, {"saves": 100}),
            EventRow("GK", (3, 4), cutoff - timedelta(hours=1), cutoff, cutoff + timedelta(days=1),
                     {"saves": 6}),
            EventRow("GK", (3, 4), cutoff, future, future + timedelta(days=1), {"saves": 90}),
        )
        result = evaluate_ablations(rows, target="saves", holdout_start=cutoff,
                                    audit_at=future, groups={"without_context": (1,)}, model="mean")
        self.assertEqual(result, {"full": AblationScore(1, 2), "without_context": AblationScore(1, 2)})
