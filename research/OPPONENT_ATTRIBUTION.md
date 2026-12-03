# GW14 same-resource attribution

Reproduce `experiments/diagnostics/opponent-attribution-gw14.json`
with `python -m research.tools.opponent_attribution`. The archived
official input bundle, exact hypothetical starting resources, rules,
source timestamps, two full forecast vectors and legal decisions are
retained in or bound by the output. Both arms share the £12.9m bank,
purchase prices, one free transfer and chip ledger. Neither uses a
chip or takes a hit.

Of the top 20 buyable players, 16 are common. Recent Five projects
eight players at seven or more points and opponent components
projects seven. These counts describe projected upside and have
no checked scorer labels.

The hold XI and bench are identical. Changing the captain from
295 to 366 explains the entire hold contrast. Comparing each
free path with its own hold path isolates the incremental action
difference. This difference includes the legal XI response to the
transfer.

| Forecast used to score both paths | Challenger minus champion, hold captain | Relative lift from the free move, XI | Challenger minus champion, free |
| --- | ---: | ---: | ---: |
| Recent Five | −0.75 | −0.50 | −1.25 |
| Opponent components | +2.17 | +1.49 | +3.66 |

The free paths share vice 31, differ in bench membership, and spend
one free transfer each. Both next balances are one free transfer.
Holding would carry two. Champion ends with £16.5m and challenger
£13.0m. Bank and rollover expose differences in purchasing flexibility,
with no projected point credit assigned. Both paths still permit 2,380
legal single swaps at the archived prices, after selling-price and
club-limit constraints. The larger bank did not increase this option
count in the retained market. Future prices and feasible multi-move
paths may differ. In the common synthetic
single-captain-absence scenarios, the free-path bench gap is +0.25
under Recent Five or +0.59 under opponent components. The vice
gap reverses sign depending on the absent captain. Neither scenario
has an estimated probability.

## Evidence and transformation audit

| Feature | Evidence and limitation |
| --- | --- |
| Venue attack, defense and clean sheets | 120 checked scores per origin. Home/away rates are shrunk with five league equivalents. Clean-sheet multipliers are Poisson proxies and have no held-out calibration. |
| Player history against the next club | Zero supported player appearances per origin. No fitted effect. A later trial would need verified club membership and opponent history, with partial pooling against the player/position baseline before any sparse residual adjustment. |
| Manager formations and XI | 80 lineup reports and 58 same-manager transitions. Observed XI changes do not establish tactical intent, injury causes or a predicted future XI. |
| Rest and congestion | Official calendar coverage for all 20 clubs measures league-only rest. It lacks cup and international load. |
| Set pieces | Later bootstrap ranks and 12 earlier converted penalties are dated observations. Misses and rank-at-kickoff coverage are insufficient for predictive inference. |
| Injury and direct matchups | No admissible paired player-level predictor from these receipts. No direct-duel features. |

Each changed component is effectively replaced by its recent value
times a ratio. The code does not add a second full goal or clean-sheet
component, and own-club attack appears only in the separately reported
team-rate proxy. Recent Five still embeds the actual recent opponent
mix and minutes. An adjustment relative to league-average opposition
can therefore compound unusually favorable or unfavorable recent
schedules. Clean sheets also inherit player appearance eligibility
from past points while the Poisson ratio models only team results.
The fixed challenger is unchanged. A follow-on exposure-centered
ablation should normalize against the player's prior opponent and
venue mix using only evidence available at each origin, and compare
on an untouched sample.
