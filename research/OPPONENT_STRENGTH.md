# Opponent and venue sensitivity

Run PYTHONPATH=. python research/tools/opponent_strength.py with the
pinned Vaastav 2023/24 merged_gw.csv. The [results](../experiments/diagnostics/opponent-strength-2023-24.json)
record source revision and hash. Four retrospective origins, GW27–30,
cover 2,254 fixture-player evaluations. Previous-round rows determine
eligibility and position. Earlier completed scores estimate attacking
and defensive strength. Target opponents and home/away come from the
final schedule and lack historical publication evidence. This tests a
calendar scenario, not genuine historical forecasts.

The fixed add-ons shrink position-specific home/away residuals, lagged
opponent goals and opposing role residuals. Player-versus-club residuals
require two earlier observed meetings and support only 14 evaluated
rows. These are team-level matches and say nothing about direct duels.
The full adjustment increased mean MAE from 0.904 to 1.021 and RMSE
from 1.914 to 1.918. Team strength without the remaining terms slightly
lowered RMSE to 1.909, while increasing MAE to 0.949. No policy was
promoted. Dated manager appointments, simultaneous tactical coverage
and distinct player-role changes remain too sparse for a matched
incremental test.

## Position-specific event opportunity across two seasons

Protocol commit 4fb7382 predeclared GW20–24 for both seasons. Run
PYTHONPATH=. python research/tools/opponent_events.py with pinned
2023-24.csv and 2024-25.csv. The reports record earlier publication
proxies, shared prior-round club/position, venue and sample thresholds.
Rows with a current-match club inconsistent with the prior roster are
excluded from this matched fixture diagnostic. Five recent labels use
the same club and position. Final-calendar target opponents remain
exploratory. No independently dated manager regime, direct duel or
defensive contribution field was available.

| Example metric, five-origin mean | 2023/24 lag → opponent | 2024/25 lag → opponent |
| --- | ---: | ---: |
| Goalkeeper saves MAE | .4495 → .4412 | .7023 → .7200 |
| Goalkeeper clean-sheet Brier | .0454 → .0442 | .0585 → .0648 |
| Defender clean-sheet Brier | .0705 → .0722 | .0716 → .0748 |
| Midfielder goals + assists MAE | .1579 → .1566 | .1639 → .1616 |
| Forward goals MAE | .1540 → .1615 | .1759 → .1786 |
| Forward 7+ points Brier | .0563 → .0596 | .0695 → .0736 |

The ten origins cover 7,603 fixture-player observations. The small
midfielder improvement repeated across these samples; goalkeeper
changes reversed. Top-rank upside diagnostics and home/away errors
are retained alongside the position metrics. They are not realized
captaincy on legal squads. Player-versus-club histories, opposing
position samples, manager pairs and direct opponent events remain
different evidence paths. No model or feature was promoted.
[Full results](../experiments/diagnostics/opponent-events-multiseason.json)
