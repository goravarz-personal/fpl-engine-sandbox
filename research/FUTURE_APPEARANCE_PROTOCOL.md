# Draft appearance evaluation after the reserved trials

This is a design for a future research trial. It assigns no origin
and creates no registration. Choose a genuinely new official origin
only after the locked rolling trial, role-window trial, usage-blend
trial and the reserved midfielder ownership block. Never substitute
an already observed origin. Record misses without reconstructing the
predeadline state. Freeze settings and the evaluation plan before
looking at target outcomes.

## Matched capture

Use the fixed position-only and last-five-shrunk settings in
`fpl_engine.appearance_audit.forecast_usage`. Anchor the decisions to
Recent Five. For a separate decision arm, hold the expected points,
transfer policy, starting squad and resources fixed and change only
captain/vice and bench ranking using the archived marginal appearance
forecasts. Register its exact ranking and tie-breaking before capture.
Until there is a validated joint distribution, report fallback and
autosub scoring from actual results, without interpreting independent
player probabilities as calibrated joint outcomes.

Retain the following in one sealed, immutable evidence package:

- Official input archive and SHA-256, exact deadline with UTC offset,
  rules and settings digests, full code commit and dependency pins.
- Official per-source endpoint, provider time if present, receipt
  time and digest. Include the normalized source and its parent
  digests, and retain the complete checked prior label cohort identity.
- Full player-fixture forecast vectors, including player ID, frozen
  club and position, official fixture ID, event, teams and kickoff.
  Include both policies' starting, appearing, zero-minute and 60+
  probabilities, conditional starter and substitute minutes, and
  unconditional expected minutes. Store unavailable values explicitly.
- Recent Five player points and each arm's XI, captain, vice and
  ordered bench. Include proposed transfers or explicit hold, chip
  choice, points deductions, purchase and selling prices, bank, free
  transfers and chip inventory. Use a hypothetical squad for public
  evidence and identical rules and initial resources for both arms.
- Independently verifiable receipt and digest for the sealed package
  before the deadline, retained with an independent copy. Use the
  existing independent timestamp and archive-verification procedures.
  Reject late seals and missing bytes without regenerating predictions.

## Settlement

Use checked, official outcomes only. Match the frozen fixture, club
and player identities and report excluded and unresolved rows. Group
double fixtures by official FPL event for scoring. Calculate start,
appearance and zero-minute Brier/log loss and reliability, minutes
MAE/RMSE, conditional minutes errors and coverage by position and
prior usage. Report sample sizes and paired uncertainty by origin
or fixture cluster. Measure 7+ identification, captain bonus,
vice fallback, autosubs and net points separately. Report decisions
that were identical and those that changed. Keep per-origin scores
separate from a genuine continuous ownership path. Keep Recent Five
provisional unless independent, same-resource results warrant review.
