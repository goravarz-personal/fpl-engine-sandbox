# Joint captain selection and shallow minutes blend

Used the same prior-only feature gate, observed evaluation weeks,
starting squads, banks, and one-week horizons as the expanded challenger
replay. All policies had identical chip treatment. The new coefficient
was fixed at 75% recent-five and 25% minutes-adjusted before this run.
The joint variant values the ordinary captain bonus in the transfer and
XI objective. Final captain, vice and autosubs use the same rule layer.

| Policy | 2025/26 net | 2026/27 net |
| --- | ---: | ---: |
| Recent-five champion | 642 | 168 |
| Joint captain, recent-five, free only | 642 | 168 |
| Shallow minutes blend, free only | 670 | 160 |
| Joint captain and shallow blend, free only | 670 | 160 |

Joint captain selection did not improve net points on either free-only
comparison. The shallow blend gained 28 and lost eight versus the
champion, with both paired intervals spanning zero. This is exploratory
because the same weeks were already observed and the archive lacks
verified deadline provenance. Retain the simpler champion until a new
time-verified sample resolves the trade-off.

```sh
python -m fpl_engine.captain_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/joint-captain-new
```
