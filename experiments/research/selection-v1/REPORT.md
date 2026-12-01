# Selection-weighted calibration and squad decisions

Monotone calibrators were fitted to rolling validation scores only,
separately for each position. The weighted variant gives five times the
sample weight to predictions in the top 15% of each position's validation
range. The uniform fit has equal weights. Both models were scored on
the previously observed evaluation weeks using identical legal starting
resources, a one-week horizon and free transfers only. Their fit does
not touch evaluation outcomes.

| Policy | 2025/26 net | 2026/27 net |
| --- | ---: | ---: |
| Recent Five free | 641 | 168 |
| Direct pooled | 574 | 147 |
| Uniform role calibration | 564 | 156 |
| Selection-weighted role calibration | 559 | 156 |

Weighting the high predicted tail did not improve results over uniform
calibration. Both calibrated variants improved on the direct model in
2026/27 and suffered further losses in 2025/26. No change to the
champion is supported. The position-level top-tail report includes
selected calibration, overlap and top captain candidate outcomes.
The validation-fit rows describe fitted calibration, not an independent
performance test.

```sh
python -m fpl_engine.selection_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/selection-new
```
