# FPL Selection Engine research and validation report

**Evidence through 1 December 2026, IST.** Recent Five remains the
provisional champion. Optimise cumulative net FPL points after deductions.
Forecast the immediate Gameweek, plan the next three to five club
matches, and replan from the new state at each deadline. Longer-term
chip opportunities are scenarios.

## What the observed samples showed

| Comparison | Observed 2025/26 net | Observed 2026/27 net |
| --- | ---: | ---: |
| Immediate Recent Five, free transfers | 641 | 168 |
| Immediate fixed position-specific windows, free transfers | 659 | 178 |
| Immediate appearance-conditioned model, free transfers | 544 | 145 |
| Rolling study's Recent Five policy | 642 | 168 |
| Five club matches, free transfers | 689 | 168 |
| Five club matches, standard hit threshold | 611 | 162 |

Compare rows within their study. The first three use an immediate,
free-only policy. The rolling study has a separately defined comparator
and a later-match decay policy. The 2026/27 rolling difference between
five-match free-only and Recent Five was zero. Its paired uncertainty
analysis does not establish a general advantage.

In a separate same-state replay, at paid origins with five-club-match
planning, the paid path averaged −18.33, −23.38 and −20.67 points versus
the free path over complete one-, three- and five-Gameweek windows,
respectively (9, 8 and 6 overlapping origins in 2025/26). Those
differences are opportunity-level contrasts. They cannot be added into
a full-season counterfactual. The 2026/27 comparison tied by the next
Gameweek, with one extra paid-path transfer.

The replay excludes target results from predictive features and uses
lagged labels. Historical timing is partly represented by a last-kickoff
plus three hours proxy, and some later variants use archived fixture
assignments without proof of publication before historical deadlines.
These studies use observed periods and support hypothesis generation.
The fixed role windows merit a separate predeclared trial. Better
aggregate player error alone did not improve the quality of decisions in
the appearance-conditioned study.

Sources and executable experiments:

- [Immediate form and club dependence](../experiments/research/recency-v1/REPORT.md)
- [Position-specific decision impact](../experiments/research/position-decisions-v1/REPORT.md)
- [Chronological replay and model comparisons](../experiments/research/chronological-v1/REPORT.md)
- [Rolling match horizons](../experiments/research/rolling-v2/REPORT.md)
- [Same-state transfer counterfactual](../experiments/research/replan-v1/REPORT.md)
- [Synthetic chip opportunity cost](../experiments/research/chip-opportunity-v1/REPORT.md)
- [Source audit and reproduction commands](sources/README.md)

## What qualifies as independent evidence

- **Historical point-in-time validity.** Verify public availability and
  retained bytes for each deadline's player universe, prices, eligibility,
  fixtures and feature inputs. Reserve genuinely untouched origins.
  Earlier observations can enter subsequent fits after their availability
  is established. A final fixture cross-check covers outcome integrity
  only. Source evidence for historical tactics, injuries, individual duels,
  international duty and venue weather remains incomplete.
- **Prospective execution.** Follow the unchanged [GW15 schedule-aware
  protocol](../experiments/protocols/GW15.md) and the separate
  [role-window protocol](role-window-trial.md). Freeze both policy outputs,
  source receipts and digests before the official deadline, with a common
  starting state and documented season rules. Preserve failures and
  eligibility skips. Both GW13 archives and paired GW14 remain pending.
- **Forecast evaluation.** Report common-player coverage, MAE, RMSE and
  signed error by position, high-scoring player identification and upper-tail
  calibration. Report schedule coverage and forecast horizon in club matches.
  A common XI and captain can still compare forecasts once actuals settle.
- **Decision evaluation.** Audit gross points, hits, net points, automatic
  substitutions and captain impact. Compare paired cumulative net points
  under equal budget, initial squad, transfers and chip allowance.
  Identify equal-resource mismatches and identical decisions before
  interpreting the scores. Report paired uncertainty over multiple checked
  origins, allowing for serial dependence. An inconclusive interval supports
  retaining the provisional benchmark.
- **Operational acceptance.** Verify deadline and no-overwrite guards,
  common checked event settlement, and reproducible audits. Keep software
  correctness, independent predictive performance and decision value
  separate. Production acceptance requires evidence for each.

The [task queue](task-queue.json) records the current entry point for each
remaining milestone.
