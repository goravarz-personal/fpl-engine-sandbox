# Next-GW and next-club-match forecasts

This is a retrospective experiment. The archive fixes future fixture
assignments and kickoff order after the fact. The replay does not use
realized target features, but cannot verify that the archived schedule
was available at each decision deadline. It counts fixtures and gameweeks
separately, keeps the full immediate GW, excludes later changed-club
labels, and excludes a game-count target that cuts through a double GW.
A simultaneous transfer between clubs in the source is treated as
unknown exposure. No opponent outcome, future player form or future
squad data enters projections.

| Season | Target | Rows | Recent-five RMSE | Flat per-match RMSE | Decay RMSE |
| --- | --- | ---: | ---: | ---: | ---: |
| 2025/26 | Immediate GW | 9,916 | 2.078 | 2.003 | 2.003 |
| 2025/26 | Next 3 club games | 7,947 | — | 4.288 | 4.092 |
| 2025/26 | Next 5 club games | 6,038 | — | 6.403 | 5.886 |
| 2026/27 | Immediate GW | 2,011 | 2.153 | 2.153 | 2.153 |
| 2026/27 | Next 3 club games | 669 | — | 4.614 | 4.387 |

These are cumulative player forecast errors at each horizon, so absolute
errors across horizons are not directly comparable. The fixed 0.825
decay acts only beyond the immediate GW. It lowers RMSE at longer
horizons, but increases evaluation MAE on all three scored long-horizon
cuts. This mixed evidence does not justify replacing recent-five as the
decision champion. There are no eligible five-game evaluation targets in
the short 2026/27 archive. The CSV contains validation data and the
coverage JSON records other exclusions. The evaluation weeks overlap
previous experiments and are not an independent holdout.

```sh
python -m fpl_engine.rolling_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/rolling-replay
python -m fpl_engine.rolling_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/rolling-replay --decisions
```

## Matched-resource decisions

| Policy | 2025/26 gross | Hits | Net | 2026/27 gross | Hits | Net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Recent five | 642 | 0 | 642 | 168 | 0 | 168 |
| Hold | 577 | 0 | 577 | 154 | 0 | 154 |
| Next three club games, free | 674 | 0 | 674 | 168 | 0 | 168 |
| Next five club games, free | 689 | 0 | 689 | 168 | 0 | 168 |
| Next three club games, hits allowed | 689 | 48 | 641 | 170 | 8 | 162 |
| Next five club games, hits allowed | 683 | 72 | 611 | 170 | 8 | 162 |

The decision solver aggregates the match prefix into gameweek points and
retains every immediate-GW fixture. At each deadline it commits the first
transfer and carries the squad and bank into the next observed week.
The three- and five-game cases can use up to eight calendar slots to
account for blanks. Input scheduling is retrospective. Chip use is
disabled for every policy, with identical initial legal squads and
transfer caps. The free-only five-game variant gained 47 net points in
2025/26 and tied in 2026/27. Its 2025/26 paired mean weekly delta interval
was −1.92 to +9.58, and bootstrap weeks do not model serial dependence.
These diagnostics support a prospective trial of the free-only challenger.
They do not establish superiority under genuine publication timing.
