# Position-specific event comparison

This is a draft for review after the existing reserved sequences.
It assigns no origin or registration. Reproduce the archived
projection diagnostic with `python -m research.tools.position_event_forecasts`.

## Fixed forecasts

- Recent Five is the reference. The goal variants replace only its
  observed goal-point contribution, using checked actual goals and
  xG from uniquely joined single-fixture observations. Verified
  player club identity is required for all recent positive minutes;
  absent support falls back to Recent Five.
- Compare a goals-only last-five-appearance estimate with three-
  and five-appearance half goals/half xG candidates. Rates are per
  minute, shrunk toward the observed position goals rate with
  450 pseudo-minutes. Multiply by the checked-label recent-usage
  prediction and the applicable position's official goal value.
  No extra opponent factor in this first comparison. It isolates
  underlying finishing evidence and avoids stacking it with the
  separate opponent challenger. The earlier lineup joins verify
  exposure identity without estimating a direct matchup.
- Keepers compare Recent Five with a shrunk team-conceding and
  player-save benchmark, then add the venue-specific attacking
  rate of the upcoming opponent. The fixture version averages
  these two team rates, each with five league-rate pseudo-matches.
  The saves estimate uses keeper minutes and a 450-minute role
  prior. A Poisson proxy gives the qualifying clean-sheet and
  threshold scoring contributions. Expected minutes are plug-in
  values and do not yield a calibrated distribution. Keeper bonus,
  penalty-related scoring and other baseline components remain
  unchanged. Save volume reflects prior keeper rate, without
  independent shots faced by the upcoming opponent.
- All arms must use one verified single-fixture/no-double origin,
  the same candidate universe, hard availability rules, season
  profile and hypothetical ownership. Use the same free-only
  optimizer and captain rules. Retain the exact code and parameter
  digests, complete forecast vectors, candidate availability,
  forecast receipt, bank and purchase prices, XI and bench, and
  independently verifiable predeadline seal. Reconfirm schedule
  jointly. Verified blanks remain zero. Defer starts with doubles
  until fixture-level labels and scoring aggregation are supported.
  Never backdate a newly obtained report.

## Evaluation

The exploratory archived inputs contain 1,246 linked appearances
at each origin, with overlap rather than independent observations.
Complete recent coverage supports 98/387 goal estimates and 3/22
keeper estimates at GW13/GW14. The hypothetical GW14 run selects
the same one transfer across all variants. Both xG windows switch
captain from 295 to 366. The keeper challenger leaves the decision
unchanged. The five-observation xG vector prefers that captain by
0.20 projected points and Recent Five prefers its own by 0.75.
These are cross-projections, without proof that either decision
was better. Neither origin supplies checked target outcomes here.

Before a new origin, preregister the fixed common arms after existing
reservations and verify source and outcome identity. Report player
MAE, RMSE, mean residual and residual variance by position on the
same eligible players, with fallback counts and a matched supported
subset. Report precision and recall for actual 7+ scorers and
actual ≤2 scorers at fixed top and bottom 20 predicted ranks.
For keepers report clean-sheet and start Brier/log loss and reliability
bands from frozen eligible probabilities, and save/minutes errors.
Point scores provide ranks, not probabilistic tail calibration.
Report arm decisions, paired net points after official substitutions,
captain fallback and hits, and cluster uncertainty across independent
origins. Preserve every existing promotion gate and champion. No
promotion attempt until independently checked evidence exists.
