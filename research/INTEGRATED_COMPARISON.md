# Integrated model and decision comparison

Recent Five stays the provisional champion. Figures compare policies
within a row. Samples, data gates and transfer rules differ across
studies, so the totals are not a league table. Independent model
superiority and realized live robustness remain open.

| Evidence family | Immediate and high-return evidence | Captaincy, transfers and net points | Coverage and evidence level |
| --- | --- | --- | --- |
| Recent Five, EWMA, role windows | Per-role error/top-decile calibration archived. Fixed position windows plus EWMA sharpen some forecasts. | Role windows 659/178 vs 641/168; EWMA 653/168 vs 641/168, all free only. | 2025/26 GW27–38 and 2026/27 GW9–11 observed archives; role-window trial awaits new guarded capture. [Recency](../experiments/research/recency-v1/REPORT.md) |
| Minutes, appearance, events, ensembles and role calibration | Several lower aggregate errors missed leaders. Appearance conditioning and role-calibration results are sensitive to high-tail errors. Start Brier improved in two exploratory studies while minutes MAE worsened. | Direct pooled 574/147 and appearance-conditioned 544/145 vs Recent Five 641/168. Roster losses dominate the attribution and captain/vice ranks matter. Selection-weighted role calibration scored 559/156. | Lagged models, LightGBM/CatBoost software checks, archived features and publication proxies. [Position decisions](../experiments/research/position-decisions-v1/REPORT.md) [Selection](../experiments/research/selection-v1/REPORT.md) |
| Captain and shallow minutes inclusion | Appearance-aware captaincy depends on conditional nonappearance and reliable high-tail estimates. | Appearance-aware captaincy 649/163 vs 642/168 in paired study. Joint captain objective tied 642/168. Shallow minutes scored 670/160. | Exploratory; no causal captain or transfer advantage. [Challengers](../experiments/research/challengers-v2/REPORT.md) [Joint captain](../experiments/research/joint-captain-v1/REPORT.md) |
| Rolling 3–5 club matches and transfer policy | Calendar-aware, all immediate doubles included. Later decay reduced some large errors while adding small errors. | Three/five-match free 674/689 vs 642 in 2025/26, tied 168 in 2026/27. Five-match paired block interval includes zero. Paid paths and hit buffers generally lost; same-state replanning captured carry costs. | Final-calendar proxy, partial archive samples. GW15 protocol remains separate. [Rolling](../experiments/research/rolling-v2/REPORT.md) [Hit counterfactual](../experiments/research/replan-v1/REPORT.md) |
| Usage regimes and opponent events | Regime shrink improved pooled minutes MAE, not trailing-three MAE. Modest midfielder G+A gains across two seasons. Defender/forward estimates mostly worsened; goalkeeper effects reversed. | Regime 295 vs 292 on four clean weekly resets; fewer top-25 high scorers. Midfield-only test below. | Final-calendar and label proxies; insufficient independent injuries, tactical transitions, edge events and opponent publication. [Minutes](STARTING_MINUTES.md) [Opponent](OPPONENT_STRENGTH.md) |
| Chips, dependence, manager and weather | Scenario mechanics and official receipt joins exist. Manager formations and lineup transitions are observations; direct duels and causal matchups lack contemporary coverage. | Synthetic chip timing can change decisions. Neither chip timing nor correlated outcomes has demonstrated independent points value. | Software/synthetic and observed acquisition only. [Chip opportunity](../experiments/research/chip-opportunity-v1/REPORT.md) [Sources](../DATA_ACQUISITION.md) |

## Predeclared incremental trials

2023/24 GW13–17 used the pinned archive, same weekly reset resources and
rules, and the formulas fixed in commit 902f922. Reproduce via
PYTHONPATH=. python research/tools/incremental_decisions.py with the
pinned 2023-24 merged_gw.csv. The [result](../experiments/diagnostics/incremental-decisions-2023-24.json)
includes both forecast errors and decision results. GW17 is included in
forecast metrics and excluded from every decision total because at
least one chosen squad lacked realized labels. Captain extras were 18
for each policy on the four common weeks. No hits or chips.

| Policy | Mean MAE | Mean RMSE | 7+ hits in top 25, 5 weeks | Net, 4 common weeks |
| --- | ---: | ---: | ---: | ---: |
| Recent Five | 1.0457 | 2.1080 | 21 | 176 |
| Usage blend | 1.0434 | 2.0954 | 21 | 180 |
| Midfielder opponent | 1.0401 | 2.1015 | 22 | 164 |

The midfielder arm improved immediate errors and found one more high
scorer, but its selected transfers reduced net decision points. The
usage arm added four points on a small observed sample. Neither
result is grounds for promotion.

## Priorities by expected decision value

1. Settle existing trials and run the locked Recent Five versus
   three-to-five match schedule trial on eligible origins. Protect the
   immediate forecast and the rolling net decision objective together.
2. Test role windows and the conservative usage blend in separate
   matched origins. Monitor 7+ tail calibration, captaincy, transfers
   and opportunity cost. The observed gains are modest and uncertain.
3. Seek independently dated rotation, role and lineup changes.
   Re-evaluate midfielder opportunity only where the source and
   decision paths differ materially. Current error gains do not
   translate to points.
4. Expand weather, alternate-ground, opponent-duel and chip evidence
   without replacing phase one trials. They have weaker current
   evidence of incremental decision value.

The [ongoing validation plan](VALIDATION_REPORT.md) distinguishes
prediction calibration, net decision evidence, and operational
acceptance. Production scheduling has not been activated.

## Continuous ownership extension

The rules were committed at cc08af5 before running. The earlier forecasts
are unchanged. The shared GW13 draft starts at the same bank, sale-price
basis, free-transfer count and candidate pool. From there, each policy
carries its own squad and bank, accumulates free transfers to the
2023/24 cap of two, can take up to one paid move per round, and settles
captain, vice and autosubs from labels. No chips are played, so chip
opportunity cost cannot be estimated from this run.

| Policy | GW13 | GW14 | GW15 | GW16 | Net | Hits | Captain extras |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Recent Five | 37 | 45 | 31 | 45 | 158 | 0 | 18 |
| Usage blend | 45 | 49 | 35 | 46 | 175 | 0 | 18 |
| Midfielder opponent | 33 | 54 | 35 | 67 | 189 | 0 | 27 |

The common comparison stops at GW17 due to missing realized outcomes
for a carried squad player. Bournemouth and Luton have no retained
match rows that week. No zero or blank player labels were imputed.
The reversal of the midfielder result relative to weekly reset is a
decision-path sensitivity over four observed rounds, not independent
evidence or a promotion case. The full report retains all bank,
free-transfer, lineup and captain transitions.
[Continuous replay](../experiments/diagnostics/continuous-ownership-2023-24.json)

Reproduce with PYTHONPATH=. python research/tools/continuous_ownership.py
and the pinned 2023/24 CSV used by the prior experiment.

### Why the midfielder ownership run reversed

These are descriptive settlement components, not independent causal
estimates. Across four common rounds, both starting XIs earned 135
points before autosubs. The midfielder path gained 27 after autosubs
and 27 captain extras, versus Recent Five's 5 and 18. Those differences
account exactly for the 31-point continuous margin, with zero hits.

| Scoring XI origin, after autosubs | Recent Five | Midfield opponent |
| --- | ---: | ---: |
| Opening squad retained | 127 | 124 |
| Acquired in an earlier replay week, then retained | 4 | 32 |
| This week's acquisitions | 9 | 6 |

The midfielder path bought Son in GW13, and he later came off the
bench in GW16 when Haaland sat out. GW16 accounted for 22 points of
the net gap, including nine captain-extra points from Salah versus
Alexander-Arnold. The baseline accumulated to two free transfers
and made two moves in GW14. The midfielder path made one move per
round, ending with £2.1m bank versus £1.5m, both with one free move.
These states and dynamic squads differ from the weekly reset.
The [attribution ledger](../experiments/diagnostics/ownership-attribution-2023-24.json)
records score components, acquisition week, starters, bench, vice,
autosubs and bank. The fixed model stays unchanged.
