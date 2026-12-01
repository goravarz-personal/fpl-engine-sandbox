# Incremental form challengers

The formulas were fixed before execution. EWMA uses 0.8 per prior round
over at most ten rounds. The role windows are eight for GK, five for
DEF/MID and three for FWD. The regime adjustment blends 25% of the last
two point totals only when the recent mean minutes differ by at least
30 from the earlier mean. The incremental forecast mixes 80% Recent
Five and 20% EWMA. Eligibility and labels follow the existing
chronological archive gate. These are observed retrospective periods,
so this run selects no production hyperparameters.

| Free-only policy | 2025/26 GW27–38 | 2026/27 GW9–11 |
| --- | ---: | ---: |
| Recent Five | 641 | 168 |
| EWMA | 653 | 168 |
| Role window | 659 | 178 |
| Minutes regime blend | 631 | 170 |
| Incremental EWMA | 643 | 165 |

The role window is a candidate for a new prospective trial and remains
unvalidated. The largest gains vary by policy and period. Full role
errors and top-decile bias are in the player CSV.

The retained mechanism panel also shows same-club residual dependence
after centering by role and week. Recent Five covariance was 0.202 and
0.226, above the within-week/role permutation 97.5th percentiles of
0.015 and 0.047. This supports testing joint scenarios that preserve
club dependence rather than presuming independent player outcomes.
The observational covariance establishes no causal effect or calibrated
joint distribution.

```sh
python -m fpl_engine.recency_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/recency-new
python -m fpl_engine.residual_dependence experiments/research/mechanism-v1/players.csv.gz artifacts/research/recency-new/club-dependence.csv
```
