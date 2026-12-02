# Paid transfers versus the same-state free alternative

Every paid decision was paired with the best free-only decision from the
same pre-transfer squad, bank, free-transfer count, forecast and horizon.
The official four-point cost is charged exactly once. The three-week
counterfactual holds both resulting squads and scores their preplanned
lineups and captain choices for the origin plus two more calendar
gameweeks. It excludes any pair without complete labels. This isolates
selected squad outcomes under a fixed hold path; further transfers and
the opportunity cost of retaining free transfers are outside that path.

| Case | Same-week wins / cases | Sum net delta | Three-week wins / cases | Sum net delta |
| --- | ---: | ---: | ---: | ---: |
| 2025/26 standard hits | 1 / 7 | -62 | 0 / 7 | -88 |
| 2025/26 +2 buffer | 1 / 7 | -27 | 2 / 7 | -33 |
| 2025/26 +4 buffer | 0 / 4 | -18 | 1 / 4 | -31 |
| 2026/27 standard hits | 0 / 2 | -10 | 0 complete | — |
| 2026/27 +2 buffer | 0 / 2 | -10 | 0 complete | — |

The two same-week wins were both GW33 under different paths and are not
independent. Positive modeled window improvement did not reliably pay
off. Audited paid objectives remain challengers; the evidence supports
continuing prospective tests with matched free resources first. Fixture
publication timing is unknown, and these observed weeks cannot serve as
a fresh holdout.

```sh
python -m fpl_engine.rolling_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/hit-audit-new --audit-hits
```
