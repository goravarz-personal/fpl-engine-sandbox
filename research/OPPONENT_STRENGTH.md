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
