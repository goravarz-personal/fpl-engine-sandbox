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

## Conditional minutes on a separate archive

Use the pinned Vaastav 2024/25 merged_gw.csv from the additional-season
study. Run PYTHONPATH=. python research/tools/conditional_minutes.py
with that CSV as the argument. Source revision and digest are in the
[results](../experiments/diagnostics/conditional-minutes-2024-25.json).
The fixed GW8–12 replay is disjoint from the 2026/27 GW11–12 study.
It uses only historical rows before the existing publication proxy and
previous-round eligibility, prices, positions and clubs. The source
does not provide verified historical release times.

The model uses a joint histogram across starts, positive-minute
nonstarts and no-minute nonstarts. A fixed three-observation population
prior shrinks a player's last five observations. Conditional expected
minutes, chance of a substitute appearance, 60-minute probability and
zero-minute probability come from the same distribution on 0–90.
The comparator fits the prior regularized start/minutes specification
with two additional classifiers for 60 and zero minutes.

| Model | Start Brier | 60 Brier | 60 accuracy | Minutes MAE | Minutes RMSE | Five-origin net points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Recent Five points | — | — | — | — | — | 235 |
| Trailing three | .1102 | .1104 | .8572 | 12.79 | 24.92 | 241 |
| Trailing five | .1073 | .1071 | .8510 | 13.47 | 24.91 | 235 |
| Conditional pooled | .1119 | .1111 | .8438 | 21.21 | 26.05 | 198 |
| Regularized | .0880 | .0926 | .8766 | 14.19 | 23.01 | 244 |

Means weight each origin equally. Each origin resets to a shared legal
£100m hypothetical draft, permits one free transfer, and settles captain,
vice and bench with no chips. The net sum is across paired weekly
resets, not a continuous season. The trailing-five minutes scoring rule
reduces to trailing-five points when the historical total minutes are
positive. Pooling different playing-time regimes provided poor expected
minutes for established starters and nonplayers. The regularized
comparator again improved probability calibration at a cost in minutes
MAE. The ranking experiment multiplies minutes by recent points per
minute, so outcomes reflect both estimates and the conversion heuristic.
The 9-point lead over Recent Five is exploratory and does not justify
promotion. See JSON for zero-minute Brier and all calibration bins.

### Where the minutes error came from

This post-hoc diagnostic stratifies the same held-out predictions by
realized selection state. It adds no features and changes no choices.

| Model | Starter signed error (1,100) | Substitute MAE (410) | Unused signed error (1,845) |
| --- | ---: | ---: | ---: |
| Trailing three | -15.01 | 19.68 | +7.32 |
| Trailing five | -16.86 | 19.12 | +8.23 |
| Conditional pooled | -30.30 | 15.50 | +16.61 |
| Regularized | -18.47 | 17.00 | +9.32 |

The pooled forecast regressed both high- and low-usage players toward
the middle. Its lower substitute MAE was outweighed by underestimating
starters and overestimating the larger unused group. Regularization
improved start and 60-minute Brier and overall minutes RMSE, while
increasing MAE versus trailing three. The probability and minutes
objectives penalize different errors. Calibrated hurdle components on
future origins remain a better test than tuning the pool weight here.

## Usage regimes on the predeclared GW15–19 sample

Protocol commit 4fb7382 preceded execution. Run the conditional minutes
script with the same pinned 2024/25 CSV and --regimes. The report retains
group coverage, calibration, errors, captain bonuses, selected moves
and the actual count of 7+ scorers among each forecast's top 25.
Start and substitute frequency use only availability-proxy-filtered
lag histories. Population fallback covers sparse histories. There is
no timed injury-return cohort.

| Policy | Start Brier | 60-minute Brier | Minutes MAE | Net points (4 common rounds) | Top-25 high returns (5 rounds) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recent Five points | — | — | — | 292 | 32 |
| Trailing three | .1096 | .1118 | 13.61 | 287 | 32 |
| Trailing five | .1108 | .1106 | 14.48 | 292 | 31 |
| Pooled conditional | .1161 | .1146 | 21.76 | 289 | 19 |
| Regularized | .0981 | .1023 | 15.59 | 286 | 25 |
| Regime conditional | .1085 | .1082 | 15.86 | 295 | 30 |

GW15 lacked realized labels for at least one selected squad and was
excluded from every policy's decision total. Required labels were
present for GW16–19. The one-free-transfer, no-chip weekly reset
makes these points comparable within the experiment, without
representing continuous ownership. Positive minutes probability is
1 minus the zero-minutes probability. Official FPL scoring can count
cards as appearance and the settlement uses the actual appearance flag.
The regime prior partly repaired pooling, and still trailed trailing
three on minutes MAE. A three-point lead on four observed paired
rounds and fewer top-25 hits do not justify promotion.
[Full results](../experiments/diagnostics/usage-regimes-2024-25.json)

## Checked official labels and historical recovery

The GW14 source-only ZIP provides 2,691 checked player–fixture usage
labels for 675 player IDs. The loader verifies archive digests, FPL
fixture event IDs, receipt deadlines, plausible minutes and unique
player–fixture identities. Per-week coverage was 670, 672, 674 and 675.
Receipts collected prior to GW14 prove availability at that origin
and can be used at later eligible origins with stable identity. They
cannot support an earlier freeze. The retained four rounds are too
limited to isolate manager effects from club and player effects.
Historical manager IDs and lineup shapes can be collected fixture by
fixture through the separate recovery tool. A match lineup shows an
observed match-level manager assignment and starting shape. It gives
no dated appointment, direct duel or evidence of a causal rotation
effect by itself.
