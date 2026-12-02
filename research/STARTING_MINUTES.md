# Chronological starts and minutes feasibility

Reproduce with PYTHONPATH=. python research/tools/starting_minutes.py.
The [report](../experiments/diagnostics/starting-minutes.json) retains
calibration bins, Brier score, MAE/RMSE, selected IDs and points.

For GW11, fit on GW10 features with GW9 history. For GW12, expand through
GW11. Predictors use earlier Gameweeks only. The common evaluation
samples have 672 and 674 players. Compare population means, trailing
three player means and fixed logistic/ridge regressions. No tuning.
All 2,691 official GW9–12 labels and the current roster used for
fixture membership were retained later. This is exploratory
retrospective research with unverified historical predictor availability.

| Model | GW11 Brier | GW12 Brier | GW11 minutes MAE | GW12 minutes MAE |
| --- | ---: | ---: | ---: | ---: |
| Population | 0.2202 | 0.2199 | 34.75 | 34.95 |
| Trailing three | 0.1243 | 0.1114 | 12.72 | 12.21 |
| Regularized | 0.0995 | 0.0884 | 15.39 | 15.13 |

Estimated minutes times prior points per minute yielded the same gross
points as ranking by recent points, 27 and 52. The common top-11
diagnostic has no squad, captaincy or transfer constraints. It does
not measure net FPL value. Dated manager preferences, cross-competition
congestion, injuries and complete substitution coverage are unavailable
at these origins. Prior minutes and starts capture player usage only.
Recent Five remains provisional.
