# Opponent exposure normalization

Reproduce with `python -m research.tools.opponent_exposure`. A is
unchanged Recent Five, B is the unchanged opponent component function
from `fd04107`, and C is a separate offline variant. The retained
diagnostic includes full forecast vectors, exact fixture archive
digests, ranking and decision cross-scores.

## Evidence and method

The FPL history establishes an eligible checked appearance and fixture.
The structured match report supplies positive minutes for the player
and identifies the club. A unique identities-and-receipts join supplies
the opponent and venue. We do not infer a player's past club from the
current player market. A recent appearance that cannot be joined,
a different verified club, missing scoring components or ambiguous
Gameweek history causes C to fall back to A.

At each origin, fit rates on checked fixtures before the most recent
five observed Gameweeks, giving 70 fit fixtures at GW13 and 80 at
GW14. This keeps direct recent exposure results out of the rate fit.
Use the same fitted team/venue attack and concession rates for past
and upcoming opponents, with the original five league-equivalent
observations as prior. These are team-level proxies estimated at the
forecast origin, without claims of availability at earlier deadlines.

Divide the upcoming rate by the mean across verified prior appearances,
shrunk toward neutrality with five upcoming-rate pseudo-observations.
Use concessions for goal and assist components, and a Poisson zero
probability from opponent scoring for the clean-sheet component.
Scale the recent component once and preserve the rest of Recent Five.
Nonappearance weeks remain in the recent points average, without
being assigned an opponent exposure. The method does not add own
attack, minutes or a second clean-sheet expectation. No parameter
was selected by GW13/GW14 performance. Compared with B, C also
uses a different fit window and stricter admission, so this ablation
compares entire research variants and cannot identify a pure effect
of changing the denominator alone.

| Origin | Eligible appearances with checked fixture | Verified club, opponent, venue and receipts | Complete player inputs for C | Changed from A under B / C | Top-20 overlap AB / AC / BC |
| --- | ---: | ---: | ---: | ---: | ---: |
| GW13 | 1,549 | 1,246 (80.4%) | 98 | 235 / 36 | 16 / 19 / 16 |
| GW14 | 1,246 | 1,246 (100%) | 387 | 211 / 210 | 16 / 17 / 17 |

These receipts overlap. GW14's 100% applies to the admitted cohort,
not all historical appearances. C changes GK/DEF/MID/FWD counts of
0/12/21/3 in GW13 and 13/62/112/23 in GW14. Projected 7+ player counts
are A/B/C 6/7/6 and 8/7/8 respectively. There are no checked target
labels with which to calculate precision or recall.

## GW14 decision comparison

All policies use the same hypothetical ownership and verified official
rules, with one free transfer, no hits and no chip. GW13 lacks a paired
starting ownership state.

| Policy | Transfer | Captain / vice | Bank | Immediate score under A / B / C |
| --- | --- | --- | ---: | --- |
| A | 4 → 87 | 295 / 31 | £16.5m | 87.00 / 84.36 / 85.13 |
| B | 161 → 52 | 366 / 31 | £13.0m | 85.75 / 88.02 / 85.67 |
| C | 161 → 52 | 366 / 31 | £13.0m | 85.75 / 88.02 / 85.67 |

B and C share an identical XI and bench, despite different player
projections. All three paths have one free transfer next and 2,380
legal single swaps at archived prices. A common four-week hold XI
tail contributes 217.24 points under A's ownership and 216.16 for
the shared B/C path. Combined immediate-plus-tail projections under
A/B/C score vectors are 304.24/301.60/302.37 for A and
301.91/304.18/301.83 for B/C. The tail uses the same five-club-match
baseline schedule and fixed holdings, excluding later transfers,
captaincy and bench fallback. This projection does not validate
continuous-ownership value.

## Validation

The existing paired protocol and minimum independent path criteria
remain in force. C is unregistered and exploratory. No genuine
realized GW13/GW14 result was available at the official check.
Recent Five remains champion. The next useful test is a separately
predeclared like-for-like denominator ablation with common score fits
and verified membership coverage, once a fresh eligible origin is
available after the reservations.
