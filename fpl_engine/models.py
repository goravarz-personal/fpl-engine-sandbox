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


@dataclass(frozen=True)
class AblationScore:
    rows: int
    mae: float


def evaluate_ablations(
    rows: tuple[EventRow, ...], *, target: str, holdout_start: datetime,
    audit_at: datetime, groups: dict[str, tuple[int, ...]],
    model: str = "hist_gradient_boosting",
) -> dict[str, AblationScore]:
    """Compare identical chronological holdout rows with named feature blocks removed."""
    from dataclasses import replace

    if not before_deadline(holdout_start, audit_at):
        raise ValueError("Audit time must follow holdout start")
    holdout = [
        row for row in rows
        if not before_deadline(row.deadline, holdout_start)
        and before_deadline(row.outcome_available_at, audit_at) and target in row.targets
    ]
    if not holdout:
        raise ValueError("No settled holdout rows")
    if any(not before_deadline(row.deadline, row.outcome_available_at) for row in holdout):
        raise ValueError("Holdout labels must follow the forecast deadlines")
    width = len(holdout[0].features)
    if "full" in groups or any(
        not indices or any(not 0 <= index < width for index in indices)
        or len(set(indices)) == width for indices in groups.values()
    ):
        raise ValueError("Feature blocks must remove a proper nonempty subset")
    training = tuple(
        row for row in rows
        if before_deadline(row.deadline, holdout_start)
        and before_deadline(row.outcome_available_at, holdout_start)
    )
    if any(len(row.features) != width for row in (*training, *holdout)):
        raise ValueError("Feature rows have inconsistent widths")

    scores = {}
    for name, excluded in {"full": (), **groups}.items():
        keep = tuple(i for i in range(width) if i not in excluded)
        projected = tuple(replace(row, features=tuple(row.features[i] for i in keep))
                          for row in training)
        estimates = [
            position_predictions(
                projected, position=row.position, features=tuple(row.features[i] for i in keep),
                feature_available_at=row.feature_available_at, deadline=row.deadline,
                targets=(target,), models=(model,),
            )[model][target]
            for row in holdout
        ]
        scores[name] = AblationScore(
            len(holdout), mean(abs(estimate - row.targets[target])
                               for estimate, row in zip(estimates, holdout)),
        )
    return scores
