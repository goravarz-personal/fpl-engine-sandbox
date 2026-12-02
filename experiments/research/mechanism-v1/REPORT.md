# Decision attribution for Recent Five

This is a diagnostic over the previously observed retrospective seasons,
with prior-only fits, identical starting resources, free transfers and
no chips. On each origin, replace the roster reached by the champion
with the challenger roster while reoptimizing a legal XI from champion
scores. Then replace XI, captain/vice ranking, and bench order in turn.
Effects telescope but depend on order. Roster effects include the
previous transfer path and are not marginal effects of one transfer.

| Change | 2025/26 points delta | 2026/27 points delta |
| --- | ---: | ---: |
| Roster and transfer path | -73 | -15 |
| XI within challenger roster | -5 | -6 |
| Captain and vice on the same XI | -19 | -2 |
| Bench priority and autosubs after other swaps | 0 | 0 |
| Transfer deductions | 0 | 0 |
| Total | -97 | -23 |

The largest loss occurred in which players were owned. The points model
reduced absolute error elsewhere while underestimating actual 7+
scorers more strongly. In 2025/26 their mean signed errors were −6.50
for Recent Five and −6.79 for the challenger. For players with at most
30 recent minutes, the challenger raised MAE from 0.318 to 0.369.
The same low-minute MAE degradation occurred in 2026/27. The error
panels include positions, clubs, prior minutes, price tiers, venue
and past opponent xGA. They identify error concentrations but do not
establish a causal optimizer effect or historical publication timing.

```sh
python -m fpl_engine.mechanism_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/mechanism-replay
```
