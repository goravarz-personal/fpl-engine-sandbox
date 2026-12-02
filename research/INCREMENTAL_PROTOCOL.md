# Incremental decision hypotheses

Predeclared before running. Use pinned 2023/24 Vaastav revision
7ca01d3821a68ced454cd1f2195be40ed697629b, GW13–17. This is a distinct
evaluation window from prior usage and opponent studies. Historical
release times and schedule revisions remain unverified.

Use the same prior-round pool, prices and positions and shared hypothetical
£100m state at every origin. Allow at most one free transfer, no chips,
and identical captain, vice and autosub rules. Drop an origin from all
decision totals if any selected player lacks an outcome. Predictions
are evaluated on common covered rows. Reset resources each week.

Compare Recent Five with (1) a blend of 80% Recent Five and 20% usage
forecast, and (2) a midfielder-only opponent modifier. For the usage
forecast, use recent points per minute multiplied by half trailing-three
minutes plus half expected minutes from regularized start probability.
The start-conditional and nonstart-conditional minutes are prior
position averages. For midfielders, multiply Recent Five by a prior
goals-plus-assists ratio observed against the scheduled opponent by
venue, shrunk by ten fixtures, minimum five. Clamp the ratio to
[0.85, 1.15]. Use the retrospective target calendar only in that arm.

Report immediate MAE/RMSE, 7+ point hits among the top 25, captain
points and common net decision totals. No model promotion or tuning.
