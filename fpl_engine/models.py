"""Chronological, position-specific models for player event targets."""

from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from math import isfinite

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
        known = [row for row in eligible if usable_target(row, target)]
        if not known:
            raise ValueError(f"No prior {position} labels for {target}")
        for model in models:
            output[model][target], = fit_target(known, (features,), target, model, seed)
    return output


def usable_target(row, target):
    value = row.targets.get(target)
    return value is not None and isfinite(value)


def fit_target(known, features, target, model, seed=42):
    y = [row.targets[target] for row in known]
    if model == "mean":
        return [mean(y)] * len(features)
    estimator = regressor(model, seed)
    if len(set(y)) == 1:
        return [y[0]] * len(features)
    columns = [f"feature_{index}" for index in range(len(features[0]))]
    x = pd.DataFrame([row.features for row in known], columns=columns)
    estimator.fit(x, y)
    return estimator.predict(pd.DataFrame(features, columns=columns)).tolist()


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
        and before_deadline(row.outcome_available_at, audit_at) and usable_target(row, target)
    ]
    if not holdout:
        raise ValueError("No settled holdout rows")
    if any(not before_deadline(row.feature_available_at, row.deadline) for row in holdout):
        raise ValueError("Holdout features must precede their forecast deadlines")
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

    cohorts = {}
    for position in sorted({row.position for row in holdout}):
        known = [row for row in training if row.position == position and usable_target(row, target)]
        if not known:
            raise ValueError(f"No prior {position} labels for {target}")
        if any(not before_deadline(row.feature_available_at, row.deadline)
               or not before_deadline(row.deadline, row.outcome_available_at) for row in known):
            raise ValueError("Training row has invalid temporal or feature alignment")
        cohorts[position] = known, [row for row in holdout if row.position == position]

    scores = {}
    for name, excluded in {"full": (), **groups}.items():
        keep = tuple(i for i in range(width) if i not in excluded)
        errors = []
        for known, observed in cohorts.values():
            projected = tuple(replace(row, features=tuple(row.features[i] for i in keep)) for row in known)
            features = [tuple(row.features[i] for i in keep) for row in observed]
            estimates = fit_target(projected, features, target, model)
            errors.extend(abs(estimate - row.targets[target]) for estimate, row in zip(estimates, observed))
        scores[name] = AblationScore(len(errors), mean(errors))
    return scores


def walk_forward_calibration(validation: tuple[ValidationPrediction, ...], *, audit_at: datetime,
                             minimum_training_origins: int = 2) -> list[dict]:
    """Audit learned versus equal weights without using labels received after each origin."""
    if type(minimum_training_origins) is not int or minimum_training_origins < 1:
        raise ValueError("Minimum training origins must be a positive integer")
    if not validation:
        return []
    names = sorted(validation[0].estimates)
    if not names or any(
        set(row.estimates) != set(names)
        or not before_deadline(row.predicted_at, row.deadline)
        or not before_deadline(row.deadline, row.outcome_available_at)
        or not isfinite(row.actual) or not all(isfinite(v) for v in row.estimates.values())
        for row in validation
    ):
        raise ValueError("Walk-forward calibration requires aligned chronological forecasts")
    reports = []
    for origin in sorted({row.deadline for row in validation if before_deadline(row.deadline, audit_at)}):
        training = tuple(row for row in validation if before_deadline(row.outcome_available_at, origin))
        training_count = len({row.deadline for row in training})
        targets = [row for row in validation if row.deadline == origin]
        current = {"deadline": origin.isoformat(), "training_origins": training_count,
                   "expected_targets": len(targets)}
        if any(not before_deadline(row.outcome_available_at, audit_at) for row in targets):
            reports.append(current | {"status": "incomplete_outcomes"})
        elif training_count < minimum_training_origins:
            reports.append(current | {"status": "insufficient_prior_origins"})
        else:
            weights = calibrate_weights(training, origin)
            calibrated = [sum(weights[name] * row.estimates[name] for name in names) - row.actual
                          for row in targets]
            equal = [mean(row.estimates.values()) - row.actual for row in targets]
            reports.append(current | {"status": "scored", "weights": weights, "metrics": {
                label: {"mae": mean(map(abs, errors)), "rmse": mean(e * e for e in errors) ** .5}
                for label, errors in (("calibrated", calibrated), ("equal", equal))}})
    return reports
