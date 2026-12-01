# One-to-five-match decisions and adaptive thresholds

This expands the same observed periods and retains the Recent Five
champion. The archive does not establish original assignment times.
Match-level windows preserve every immediate-GW fixture, including
doubles, and skip blank weeks when counting club matches. Later forecasts
decay toward the position prior. Starting squads, bank, free transfers
and the no-chip rule are identical. The adaptive policy uses two matches
for an immediate double or under 72 hours of rest, five for a blank or
prior opponent xGA below 1.15, and four otherwise. These thresholds were
declared for the run. Historical injury and international travel
schedules were unavailable; elapsed rest alone does not identify them.

| Policy | 2025/26 net | 2026/27 net |
| --- | ---: | ---: |
| Recent Five | 642 | 168 |
| One-match free | 672 | 168 |
| Two-match free | 679 | 168 |
| Three-match free | 674 | 168 |
| Four-match free | 687 | 168 |
| Five-match free | 689 | 168 |
| Adaptive free | 688 | 162 |
| Five-match, standard hit threshold | 611 | 162 |
| Five-match, +2-point decision buffer | 658 | 162 |
| Five-match, +4-point decision buffer | 656 | 168 |

Buffers affect only the optimization threshold. Every paid transfer is
charged the official four points in the reported net score. In 2025/26
the standard, +2 and +4 five-game cases paid 72, 36 and 24 points while
free-only paid zero. All buffered results trail free-only. The adaptive
free policy lost to the champion twice in 12 weeks and its worst weekly
delta was −8; in 2026/27 it lost in two of three weeks. The per-week
and summary CSVs include gross, hits, net, transfer efficiency and
descriptive paired uncertainty. These observed periods do not justify
adopting an adaptive or paid policy.

## Why MAE and RMSE diverge

Against flat five-game forecasts in 2025/26, decay worsened absolute
error for 3,417 of 3,823 rows whose baseline error was at most two.
That band added 5,354 absolute-error points. In the band whose baseline
error exceeded five, decay reduced absolute error by 2,392 and squared
error by 51,180. The large-error improvement dominates RMSE, while the
many additional small misses dominate MAE. See `error-tradeoffs.csv`
for all horizons and bands. This analysis diagnoses the already-known
error trade-off and does not retune the decay.

```sh
python -m fpl_engine.rolling_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/rolling-v2-new --decisions --expanded
python -m fpl_engine.rolling_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/rolling-v2-new
```

The additional serial-risk audit resamples contiguous blocks without
bridging missing weeks. For five-game free-only in 2025/26, the block
interval for mean weekly delta is −0.17 to +7.83. Leave-one-week-out
cumulative deltas range from +26 to +63. Both 2026/27 policies tied,
and the three-week evaluation is too short for stable uncertainty.
`serial-risk.csv` is reproducible with `python -m fpl_engine.decision_risk`.
