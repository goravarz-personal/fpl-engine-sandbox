# Outfield scale, common continuation and checked GW13

## Scale reconciliation

Run `python -m research.tools.outfield_scale_audit`. The 336
eligible outfield players share exactly one scheduled GW14 match
and the same prior scoring sample in this comparison. There are
234 outfield players without the full joined component history and
29 supported players masked or missing at the first deadline.
The calculation explicitly reconciles the historical contribution
sum to Recent Five and the projected contribution sum to the
outfield total. The residual remains identical. No outcome was
used to fit or rescale either vector.

| Component | Mean outfield minus Recent Five |
| --- | ---: |
| Appearance threshold points | −0.228 |
| Clean sheets | −0.096 |
| FPL assists | −0.040 |
| Defensive contributions | −0.039 |
| Goals | −0.016 |
| Concession deductions | +0.048 |
| Historical residual | 0.000 |
| Total | −0.370 |

Projected usage averaged 8.57 minutes less than the same player's
observed prior sample. Hold usage at that observed histogram while
keeping all other outfield model settings fixed. The mean rises
from 1.964 to 2.352, versus Recent Five at 2.334. This isolates
a forecast design choice, without claiming that historical usage
would repeat. Among the 20 highest Recent Five outfield forecasts,
the same counterfactual rises from 4.062 to 5.152 but remains below
Recent Five's 6.725. Goal, clean sheet and assist estimates explain
a substantial part of the remaining disagreement. This is evidence
of top-end compression in forecasts, without a checked top-scorer
result for the outfield arm. xA remains distinct from FPL assists.

## Horizon control

Run `python -m research.tools.outfield_decision_sensitivity --common-tail`.
Use the same hypothetical squad, prices, bank and club calendar as
the predecessor. Use a common Recent Five fixture-vector tail for
every arm after GW14. This design isolates first-week forecast
differences without crediting future model variations that are not
available for all arms. All optimize weekly XIs, first captain and
a fixed post-transfer squad through 1/3/5 matches. Future autosubs,
captain bonuses, transfers and chip costs remain outside the objective.

At five fixtures, both Recent Five and outfield choose 4 → 87 in
the free-only case. Captains differ (295 versus 366). Both choose
the same two moves and take a four-point hit if that option is
permitted. The outfield model preferred a free-only path with its
distinct future vectors in the earlier experiment. The hit
conclusion is therefore sensitive to the continuation assumption.
These are cross-projected points under a horizon control, without
independently realized transfer evidence.

## Genuine GW13 settlement

The FPL bootstrap was received at 20:11:56 IST on 4 December 2026.
GW13 is finished and data-checked. GW14 remains unfinished and
unchecked. Reproduce offline with
`python -m research.tools.replay_checked_gw13`. The retained zip
contains only public raw result receipts. The replay verifies byte
digests and frozen forecast identities before settlement.

The original, matched prior-three and matched lag-reference
hypothetical decisions each scored **50 net**. Each had six
captain bonus points, a two-point autosub increment and zero hits.
The prior-three expected 62.88, versus 90.80 for the lag reference.
The matched pair chose identical actions, giving a zero realized
decision difference. This is one checked prospective decision
result from a reserved trial. The frozen payloads retain decisions
and total projected score but no full player forecast vectors.
There is no eligible player ranking or outfield accuracy comparison
to reconstruct from those payloads.

## Future matched evaluation

This specification assigns no registered origin. Preserve all
existing reservations. At a genuinely new eligible deadline after
them, freeze the whole candidate universe, market, availability,
complete fixture vectors, dated source bytes/digests, code revision,
resources and identical legal decision/scoring assumptions. Bind
the immutable seal to an independently observed predeadline time.
Preserve a second retrievable copy and actual checked outcomes
when available. Skip missing artifacts without reconstructing them.

Use `rank_metrics` only after official outcome and seal admission.
Report forecast bias/MAE, 7+/10+ precision and recall, held common
coverage and captain actual points by goalkeeper/outfield position.
Score 60+ minute rows as a diagnostic subgroup, without filtering
the ranking by subsequently realized minutes. Compare common legal
XI, vice, bench, autosubs and net points with paired origin-level
uncertainty. Evaluate continuous ownership and paid hits only
when subsequent market and availability receipts support them.
Retain the existing independent promotion gates.
