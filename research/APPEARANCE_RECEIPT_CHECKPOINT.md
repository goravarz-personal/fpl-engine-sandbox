# Appearance research on checked receipts

The 3 December 2026 09:40:49 IST official bootstrap receipt had
SHA-256 `d59b966679e8a49f43a911e56a8098c3f461d89187c15e3954d10d3a1de4d4b4`.
GW13 and GW14 both had `finished=false` and `data_checked=false`.
GW14 was the official next event. None of the three genuine
frozen variants met the settlement gate. No actual score,
7+ scorer set, player error or decision attribution was inferred.

## Verified input and holdout counts

| Input origin | Eligible checked prior player-fixture labels | Target player-fixture forecasts | Eligible checked target outcomes |
| --- | ---: | ---: | ---: |
| GW13 | 3,360 | 675 | 0 |
| GW14 | 2,691 | 675 | 0 |

The two training counts overlap and must not be added. The
GW13-to-GW14 source comparison found no subsequently checked GW13
labels. The scorer requires the exact archived fixture identity,
kickoff, club and player join. It computes Brier score, log loss,
five fixed calibration bands, minutes MAE/RMSE and separate
conditional start/substitute minutes errors only on a common
eligible outcome cohort. Those metrics are unavailable at this
checkpoint. The synthetic tests verify the scoring logic.

The challenger mixes at most five prior player appearances and
nonappearances with three pseudo-observations from the position
histogram. Position-only distributions are the comparison baseline.
These are fixed software research settings without tuning. The
three-way minute histogram yields start probability, expected
starter and substitute minutes, zero-minute probability and
expected minutes. Positive minutes are distinct from FPL scoring
appearance when a card records play. Manager selection, injuries,
international travel, congestion and home-away effects are not
fitted because coverage and independent calibration are unresolved.

## Fixed-choice scoring sensitivity

GW14's stable chosen captain 295 and vice 31 had projected
start probabilities of .681 and .734. Their zero-minute
probabilities were .235 and .227. Expected minutes were 60.39
and 65.95 against the positional priors of 23.25 and 33.88.
These are model projections. Bench candidate 497 had .885
zero-minute probability and 10.25 projected minutes.

The stable expected GW14 net is 87.0. The separate existing
empirical scenario method uses the same archived origin and legal
resources. Exact autosub and captain-fallback scoring in 200
evaluation draws yielded zero incremental mean points from the
candidate captain/vice or outfield bench order. Those draws did
not evaluate the new appearance histogram against realized
points. They do not justify any calibrated probability or
downside claim. No challenger qualifies for promotion.

Reproduce the diagnostic with:

```sh
PYTHONPATH=. python research/tools/appearance_checkpoint.py
```

The next independent task is to obtain genuinely checked
GW13 and GW14 outcomes and settle the genuine frozen paths
without rerunning their forecasts. Use the archived source
cohort to assess research appearance calibration separately.
When eligible, pair expected minutes and nonappearance
estimates with real captain, bench and lineup scoring on a
fresh post-reservation holdout. Direct matchups and opponent
context still require independent source coverage.
