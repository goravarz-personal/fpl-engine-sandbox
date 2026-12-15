"""Fit a conservative attacking-points residual adjustment for research."""

from dataclasses import dataclass
from math import isfinite
from statistics import mean, pstdev


@dataclass(frozen=True)
class AttackingChannel:
    sample_size: int
    possession_mean: float
    possession_scale: float
    coefficient: float

    def adjust(self, attacking_points: float, possession: float | None) -> float:
        if possession is None or self.possession_scale == 0:
            return attacking_points
        _validate_possession(possession)
        normalized = (possession - self.possession_mean) / self.possession_scale
        return max(0.0, attacking_points + self.coefficient * normalized)


def _validate_possession(value: float) -> None:
    if not isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Possession must be a percentage between 0 and 100")


def fit_channel(
    admitted_history: list[tuple[float, float]],
) -> AttackingChannel | None:
    """Fit to prior-only possession estimates and checked point residuals.

    The caller must gate fixture identities and source receipts before
    assembling this one-position history.
    """
    for possession, residual in admitted_history:
        _validate_possession(possession)
        if not isfinite(residual):
            raise ValueError("Expected a finite attacking-points residual")
    if len(admitted_history) < 100:
        return None
    possession_values = [possession for possession, _ in admitted_history]
    center, scale = mean(possession_values), pstdev(possession_values)
    if scale == 0:
        return AttackingChannel(len(admitted_history), center, scale, 0.0)
    standardized = [(possession - center) / scale for possession in possession_values]
    numerator = sum(z * residual for z, (_, residual) in zip(standardized, admitted_history))
    denominator = sum(z**2 for z in standardized) + 10
    return AttackingChannel(len(admitted_history), center, scale, numerator / denominator)
