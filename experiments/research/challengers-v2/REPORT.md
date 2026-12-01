# Expanded decision-focused challenger replay

The two seasons are exploratory retrospective diagnostics. Snapshot
publication cannot be independently verified. The protocol was set before
this run. The 2025/26 GW27–38 span had previously appeared as model training
data, and the 2026/27 GW9–11 span had already been evaluated. Neither is
untouched independent evidence. GW12 was omitted because the archived
summary was not checked. For the decision spans, five free transfers and
four-point hits apply in both seasons. Chips are disabled for every policy,
and the 2025/26 opening weeks and special midseason transfer grant are
outside decision scoring.

| Policy | 2025/26 GW27–38 net | 2026/27 GW9–11 net |
| --- | ---: | ---: |
| Recent five | 642 | 168 |
| Minutes-adjusted | 652 | 156 |
| Recent five with appearance-aware captaincy | 649 | 163 |
| Position shrinkage 3 | 636 | 168 |
| Event model | 586 | 147 |
| Event top-tail calibration | 622 | 152 |
| Hold | 577 | 154 |
| Recent one | 265 | 102 |

The event top-tail calibration fit on validation only. It improved net
points versus the event model in both periods while trailing recent five.
The shorter recent-one window paid 348 and 56 points in hits. The
appearance-aware captain policy supplied seven additional points in the
first period and lost five in the second. Recent five stays provisional
champion. Model errors and top-decile signed bias are in `players.csv`.

From identical starting squads and cash, capped-free approaches with
one-, three-, five-, or eight-week objectives scored 641–642 and 168.
Allowing hits in the longer flat-horizon cases reduced net points to
495–517 and 146–162. Those cases repeat the same origin score across
future weeks, so they diagnose repeated-score extrapolation and transfer
aggression. They are not forecasts for the next actual 3–5 games.
The minutes-adjusted paired mean weekly delta interval spans zero in
both seasons. The paired week bootstrap ignores serial dependence; use
it descriptively. Gross points, hits, captain bonus, and each weekly
decision are retained in the CSVs.

Reproduce with:

```sh
python -m fpl_engine.challengers artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/challengers-v2-new
```
