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

### Longer continuous ownership and bench resilience

The separately predeclared stale-price variant settled 2024/25 GW29–38
from identical £100m draft resources and season transfer rules. It carries
a prior observed price only across a confirmed blank. Settled points use
final official FPL assignments from the pinned archive. Historical price
and fixture publication at the deadline remain unverified. Chips were
disabled equally across policies.

| Policy | Net points | Hit points | Captain extras | Autosub points | Closing market plus bank | Closing liquidation plus bank |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Recent Five | 409 | 12 | 31 | 8 | £101.1m | £100.1m |
| Usage blend | 408 | 12 | 30 | 8 | £101.0m | £100.0m |
| Midfielder opponent | 464 | 24 | 57 | 16 | £100.8m | £100.1m |

All finished with one free transfer. Bench cost at GW38 was £17.7m,
£17.7m and £17.4m. The strict experiment stopped before GW29; the
calendar-only variant settled GW29 and stopped at missing price evidence
in GW30. Report the 10-round result only as a stale-price retrospective
scenario.

Across the ten rounds, total projected bench points were 20.6/20.0/17.6
and realized raw bench points were 23/23/21 in policy order. Midfielder
had six starter absences versus four in each other policy. Reversing
bench order changed zero settled points in all three policies. The
appearance-aware captain/vice rule changed zero pairs. Trailing-five
selected-starter appearance Brier was .0276/.0276/.0407, worsening to
.0419/.0419/.0523 under symmetric Beta(1,1) shrinkage. Confirmed blanks
are excluded from this Brier. These comparisons give no evidence of
systematically stronger benches or useful appearance shrinkage in this
window. The captain extras explain 26 of the 55-point midfielder-policy gain
over Recent Five, and autosubs a further eight. Prospective decision
effects remain unknown.

In the 400-draw shared GW14 synthetic budget stress test, rewarding all
15 selected players instead of the XI raised bench spending from £17.5m
to £20.1m, with projected XI points of 81.5 in both drafts and bank
falling from £18.6m to £15.6m. Simulated net points with no chip changed
from 89.98 to 90.23. The test uses archived empirical draws and two
draft objectives; its spare budget and fixed XI projections do not
identify a tight-budget starting-XI opportunity cost.

See the three matching files under `experiments/diagnostics` and run:

```sh
PYTHONPATH=. python research/tools/bench_resilience.py ARCHIVE_CSV \
  experiments/diagnostics/ownership-expansion-2024-25-stale-price.json \
  --calendar-files FIXTURES_CSV TEAMS_CSV
```

For 2022/23, the archived starts column is unusable before GW16. The
official lineup endpoint returned a full 22-player fixture-one lineup
with all player identities joined to FPL codes. The December 2026 receipt
supports a present-day recovery pilot. It cannot timestamp the information
at a 2022 prediction origin. A predeclared replay also requires explicit
GW7 calendar handling and verified settlement outcomes for each retained
player. Recent Five remains the provisional champion.

The same fixed-decision bench and captain counterfactuals on the original
2023/24 four-round attribution sample are saved in
`experiments/diagnostics/bench-resilience-2023-24.json`. It is an audit of
already observed decisions and keeps that experiment intact.

In the four-round replay, the midfielder policy projected 25.36
bench points versus 17.0 for Recent Five, and realized 39 versus 12
raw bench points. Bench reversal cost the midfielder policy three
settled points, leaving 19 of its 22-point autosub advantage under
that counterfactual. Appearance-aware captain and vice choice did
not change any pair. The ten-round replay showed the opposite
ordering of projected bench strength, so the bench finding depends
on the sample and the realized absence pattern.

The repaired, separately predeclared 2022/23 sensitivity verified 1,914
starts against positive-minute FPL records and settled GW6 at 39 net
each under all three policies. All earned nine captain extras and one
autosub point and paid zero hits. The common replay stops at GW7's
league-wide blank pending documented transfer-state treatment. The
original unmodified archive still stops at GW6. See
`experiments/diagnostics/ownership-expansion-2022-23-recovered-gw6.json`.

### Binding bench budget stress test

The predeclared GW14 synthetic test used common seed-42 scenarios and a
£61.6m least-cost legal squad. All six optimized states spent the entire
cap. The full-squad objective is scored with standard rules and no chip.

| Cap | XI/full-15 projected XI | XI/full-15 mean autosub points | XI/full-15 mean net points |
| --- | --- | --- | --- |
| £64.1m | 43.5 / 43.0 | 0.1175 / 0.4125 | 51.2825 / 51.2300 |
| £66.6m | 63.75 / 62.5 | 0.2925 / 1.3700 | 74.0100 / 74.1600 |
| £69.1m | 71.25 / 66.5 | 0 / 1.1575 | 81.0650 / 77.0250 |

At the highest cap, the full-squad objective put £1.3m more on the
bench, gained 1.1575 simulated autosub points and lost 4.04 net.
Captain extras were equal within each cap. The single-move upgrade
proxy found zero ways to improve the player projection from any draft
without breaching price, club or role constraints. All three caps are
far below the ordinary opening budget. This stress test establishes
a mechanical trade-off, with no general bench spend rule.

[Reproducible results](../experiments/diagnostics/binding-bench-gw14.json)

### New 2023/24 midfielder ownership comparisons

The 16 preregistered GW29–38 sensitivity cells all settled GW29 and
stopped at GW30 because blank clubs' retained players lacked prior-round
price rows. The midfielder policy tied in 10 cells, lost a point in
four and gained a point in two. The wins came from the minimum-cost
opening sensitivity with two free transfers and permission for a hit.
The two opening budgets happened to produce identical points per
otherwise matched cell. These are 16 settings for one realized round,
so they do not test long ownership or establish statistical confidence.

In the separately preregistered two-round scenario, official archived
predeadline player prices resolved the GW30 missing-price stop. Both
policies used the same projected initial squad, £100m opening
resources, one opening free transfer, free-only planning and no chips.
Recent Five scored 28 and 54 while the midfielder policy scored 28
and 63. Captain extras were 5 versus 8 overall, with zero hit and
autosub points for both. The closing banks were £14.6m and £16.3m
and both carried one free transfer. Captures supplied verified price
observations. The feature history and fixture calendar retain
retrospective assumptions and this remains a two-round sensitivity.
No promotion is supported. See the ownership grid JSONL, summary and
verified prices ledgers in `experiments/diagnostics/`.
