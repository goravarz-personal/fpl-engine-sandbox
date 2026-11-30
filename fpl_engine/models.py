"""Chronological, position-specific models for player event targets."""

from dataclasses import dataclass
from datetime import datetime
from statistics import mean

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from fpl_engine.forecast import before_deadline


@dataclass(frozen=True)
class EventRow:
    position: str
    features: tuple[float, ...]
    feature_available_at: datetime
    deadline: datetime
    outcome_available_at: datetime
    targets: dict[str, float]


def position_predictions(
    rows: tuple[EventRow, ...],
    *,
    position: str,
    features: tuple[float, ...],
    feature_available_at: datetime,
    deadline: datetime,
    targets: tuple[str, ...],
    models: tuple[str, ...] = ("mean", "hist_gradient_boosting"),
    seed: int = 42,
) -> dict[str, dict[str, float]]:
    """Fit on labels already known at the target deadline for the same position."""
    if not before_deadline(feature_available_at, deadline):
        raise ValueError("Prediction features must be available before the deadline")
    eligible = [
        row for row in rows if row.position == position
        and before_deadline(row.deadline, deadline)
        and before_deadline(row.outcome_available_at, deadline)
    ]
    if any(not before_deadline(row.feature_available_at, row.deadline)
           or not before_deadline(row.deadline, row.outcome_available_at)
           or len(row.features) != len(features) for row in eligible):
        raise ValueError("Training row has invalid temporal or feature alignment")
    output = {model: {} for model in models}
    for target in targets:
        known = [row for row in eligible if target in row.targets]
        if not known:
            raise ValueError(f"No prior {position} labels for {target}")
        columns = [f"feature_{index}" for index in range(len(features))]
        x = pd.DataFrame([row.features for row in known], columns=columns)
        forward = pd.DataFrame([features], columns=columns)
        y = [row.targets[target] for row in known]
        for model in models:
            if model == "mean":
                output[model][target] = mean(y)
                continue
            estimator = regressor(model, seed)
            estimator.fit(x, y)
            output[model][target] = float(estimator.predict(forward)[0])
    return output


def regressor(name: str, seed: int):
    if name == "hist_gradient_boosting":
        return HistGradientBoostingRegressor(max_iter=100, random_state=seed)
    if name == "lightgbm":
        from lightgbm import LGBMRegressor

        return LGBMRegressor(random_state=seed, n_jobs=1, verbosity=-1)
    if name == "catboost":
        from catboost import CatBoostRegressor

        return CatBoostRegressor(random_seed=seed, thread_count=1, verbose=False,
                                 allow_writing_files=False)
    raise ValueError(f"Unknown model {name}")


@dataclass(frozen=True)
class ValidationPrediction:
    deadline: datetime
    predicted_at: datetime
    outcome_available_at: datetime
    estimates: dict[str, float]
    actual: float


def calibrate_weights(validation: tuple[ValidationPrediction, ...], deadline: datetime) -> dict[str, float]:
    """Minimize squared error over already settled chronological predictions."""
    import numpy as np
    from scipy.optimize import minimize

    eligible = [
        row for row in validation
        if before_deadline(row.deadline, deadline)
        and before_deadline(row.outcome_available_at, deadline)
    ]
    if not eligible:
        raise ValueError("No previously settled validation predictions")
    names = sorted(eligible[0].estimates)
    if not names or any(
        set(row.estimates) != set(names)
        or not before_deadline(row.predicted_at, row.deadline)
        or not before_deadline(row.deadline, row.outcome_available_at)
        for row in eligible
    ):
        raise ValueError("Validation predictions require identical models and chronological labels")
    matrix = np.array([[row.estimates[name] for name in names] for row in eligible])
    actual = np.array([row.actual for row in eligible])
    if not np.isfinite(matrix).all() or not np.isfinite(actual).all():
        raise ValueError("Validation data must be finite")
    result = minimize(
        lambda weights: np.mean((matrix @ weights - actual) ** 2),
        np.full(len(names), 1 / len(names)),
        bounds=[(0, 1)] * len(names),
        constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1},
    )
    if not result.success:
        raise RuntimeError(f"Ensemble calibration failed: {result.message}")
    return dict(zip(names, map(float, result.x)))
