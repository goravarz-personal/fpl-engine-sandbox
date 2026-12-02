# Does better immediate points error buy better decisions?

This comparison reuses the observed migration periods. Every policy
uses the same starting resources, one-week horizon, free-only rule and
chip exclusion. Both challengers use expanding fits and evidence
available at each archived deadline proxy. No model was calibrated
on these outcomes.

| Policy | 2025/26 GW27–38 net | 2026/27 GW9–11 net |
| --- | ---: | ---: |
| Recent Five free | 641 | 168 |
| Direct pooled | 574 | 147 |
| Appearance-conditioned | 544 | 145 |
| Appearance-conditioned with vice fallback in captain ranking | 543 | 145 |

The models that improved player-level MAE and RMSE led to worse legal
squad and captain decisions. The conditioned model had the same number
of transfers and no hits. Captain bonuses decreased by 18 and five.
The remaining loss therefore comes from lineup results, not captaincy
or hits alone. This aligns with the earlier high-score error audit.
Descriptive paired intervals include zero. No challenger is promoted.
The CSV gives full per-week figures and realized captain contributions.

```sh
python -m fpl_engine.position_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/position-decisions-new --decisions
```
