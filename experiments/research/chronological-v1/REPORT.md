# Chronological migration replay

This is an exploratory retrospective comparison. The archive cannot verify
when its player prices, eligibility snapshots, or fixture assignments became
available. Prior-week snapshots define the candidate pool. Realized
target-week player and fixture outcomes are kept out of features. The
retrospective target fixture assignment and home/away enter M4 and later
variants. Past results are admitted only for archived finished and checked
rounds, using last kickoff plus three hours as an availability proxy.

The chronological split assigns 2026/27 GW2–8 to validation and GW9–12 to
holdout. The archived GW12 summary was unfinished and unchecked, even though
the fixture file had results, so this replay excluded it. There were 4,551
validation player rows, 2,011 holdout rows, and no missing target labels for
the prior-week candidate set. The ensemble weights and shrinkage weight
were selected exclusively on validation. Models refit using only earlier
available labels per prediction deadline, without tuning on holdout scores.

| Policy | Holdout points MAE | Points RMSE | Gross and net FPL points |
| --- | ---: | ---: | ---: |
| Recent points mean | 1.159 | 2.153 | 168 |
| Half-weight shrinkage | 1.284 | 2.147 | 168 |
| M1 historical points | 1.187 | 2.093 | 138 |
| M2 form and lagged minutes | 1.124 | 2.035 | 158 |
| M3 underlying events | 1.129 | 2.037 | 147 |
| M4 opponent strength and venue | 1.123 | 2.030 | 150 |
| M5 prior opponent-club exposure | 1.113 | 2.024 | 143 |
| M9 league rest and congestion | 1.116 | 2.023 | 156 |
| M10 validation-weighted ensemble | 1.118 | 2.025 | 156 |
| Hold the starting squad | — | — | 154 |

All policies started from the same £93.5m legal squad, £6.5m bank, and one
free transfer. Each used the same one-week horizon and formation, scoring,
and transfer rules. Chips were disabled for every policy. No policy paid
hits. The net points include captaincy and autosubs. Weekly gross, hits,
net, transfer counts, and captain bonus are in the CSV. This small sample
favors the lagged-points transfer policy for the actual decision objective.
Lower player-level prediction error did not translate into more FPL points.

Validation RMSE selected a position-mean prior weight of 3. It reduced
holdout RMSE from 2.153 to 2.116, while MAE rose from 1.159 to 1.244. Weight
6 reduced the live projections in the frozen-lineup counterfactual but
produced 2.164 holdout RMSE here. This is reason to retain the unshrunk live
benchmark and compare predeclared candidate priors prospectively. It does
not justify promoting any retrospective winner.

The minutes model reduced RMSE from 24.60 to 21.63 with a slight rise in
MAE. Each tested event model reduced RMSE against its position mean for
goals, assists, clean sheets, saves, defensive contribution, and bonus.
The M9 ablations show small differences. M6 to M8 and M9 weather were
skipped because the data could not support comparable coverage or direct
individual opponent duels.

Two initial runs refused to generate a complete replay because they
assumed checked labels for every requested week. The corrected runner
explicitly excludes the unfinalized archive week and records it. The
reproduced legacy metrics and hash comparison match their existing archived
versions byte for byte. Their different features and eligibility prevent
interpreting raw score differences as improvements.

## Reproduce

Run from the checkout with the migrated sources extracted and pinned
dependencies installed.

```sh
python -m fpl_engine.reproduce artifacts/migration/legacy artifacts/research/legacy-replay-new
python -m fpl_engine.research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/replay-new
python -m fpl_engine.research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/replay-new --calibration-only
```
