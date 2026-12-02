"""Empirical start, substitute and nonappearance distributions."""

from dataclasses import dataclass
from math import isfinite

import numpy as np


@dataclass(frozen=True)
class MinutesForecast:
    probability_start: float
    start_minutes: float | None
    probability_substitute_given_not_start: float | None
    substitute_minutes: float | None
    probability_sixty: float
    probability_zero: float
    expected_minutes: float


def counts(observations):
    """Histogram of joint selection states and official fixture minutes."""
    result = np.zeros((3, 91))
    for start, minutes in observations:
        if start not in (0, 1) or not 0 <= minutes <= 90 or int(minutes) != minutes:
            raise ValueError("Expected binary starts and integer fixture minutes between 0 and 90")
        branch = 0 if start else 1 if minutes else 2
        result[branch, int(minutes)] += 1
    return result


def minutes_forecast(observations, *, prior=None, prior_weight=0):
    """Mix a player histogram with fixed pseudo-observations from earlier labels."""
    joint = counts(observations)
    if not isfinite(prior_weight) or prior_weight < 0:
        raise ValueError("Prior weight must be finite and nonnegative")
    if prior_weight:
        prior = np.asarray(prior, dtype=float)
        if (prior.shape != joint.shape or not np.isfinite(prior).all()
                or (prior < 0).any() or not prior.sum() or prior[1, 0] or prior[2, 1:].any()):
            raise ValueError("Invalid selection and minutes prior")
        joint += prior_weight * prior / prior.sum()
    total = joint.sum()
    if not total:
        raise ValueError("A forecast requires observations or a positive prior")
    joint /= total
    start, substitute, absent = (float(value) for value in joint.sum(axis=1))
    minutes = joint @ np.arange(91)
    return MinutesForecast(
        start, float(minutes[0] / start) if start else None,
        substitute / (substitute + absent) if substitute + absent else None,
        float(minutes[1] / substitute) if substitute else None,
        float(joint[:, 60:].sum()), float(joint[:, 0].sum()), float(minutes.sum()),
    )
