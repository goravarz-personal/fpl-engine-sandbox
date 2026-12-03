# Common-continuation decision audit

The 697fcdf selector maximizes the first-Gameweek projected net
score and breaks exact ties by fewer transfers. The XI objective
has a maximum-captain proxy, then the captain/vice rule uses
prior absence frequency. The displayed gross adds just the
selected captain forecast, without vice substitution or autosub
credit. The fixed-squad rolling objective and the sequential
rolling objective may value different continuation moves. They
cannot be compared directly or added to immediate net.

The optional audit keeps the stable selection and evaluates each
generated first action with the same subsequent free-only beam,
captured future calendar, held prices and eligibility, and common
post-selection XI plus captain scoring every week. That score
deducts actual modeled hits exactly once. No chips are used or
valued. With the same modeled fixtures, the rolling candidate
chooses total expected net, then immediate net, then terminal
free transfers, then fewer first moves. Bank, purchase and sale
basis and transfer credits flow through the existing solver.
Unused credits have no point value after the horizon. Uncalibrated
empirical downside remains diagnostic and does not rank actions.

## Archived source comparisons

Used the official digest-bound predeadline GW13 and GW14 sources
and the same public 15-player hypothetical squad, £12.9m bank and
one free transfer for each comparison. No later observed price,
calendar or result entered these projections. The squad resets
across the two origins. Comparisons within an origin carry each
individual action state across the horizon. Paid alternatives
allowed one extra transfer, without forcing a hit. Reproduce with
the ON_DEMAND.md command, adding `--club-games 3` or
`--club-games 5`, `--rolling-sequence --allow-hit --decision-audit
--format json`. For GW13 set the example's target to 13 in a temporary
copy and use verified input digest
`0201c0dd799121b4d7ca5658e10756180118de3bf979739578a25e602d93863e`
for `2026-27-gw13-2026-12-01.zip`. GW14 uses the documented fixture.

| Origin | Club matches | Hold immediate / cumulative | Stable immediate / cumulative | Cumulative selector |
| --- | ---: | ---: | ---: | --- |
| GW13 | 3 | 90.80 / 235.57 | 90.80 / 235.57 | Hold |
| GW13 | 5 | 90.80 / 344.52 | 90.80 / 344.52 | Hold |
| GW14 | 3 | 83.50 / 226.45 | 87.00 / 229.95 | One free move |
| GW14 | 5 | 83.50 / 335.79 | 87.00 / 339.29 | One free move |

GW13 paths agreed on a hold. The common continuation ended with
four or five free transfers at the two horizons. GW14's free
move was 4 out and 87 in, with no hit. Rolling and paid-cap
generation chose that same move. Every GW14 path ended with one
free transfer. The hold path recovered the move in the shared
continuation. The 3.5-point projected advantage is entirely in
the first round in this scenario. No independent realized
improvement or horizon advantage can be inferred.

## Immediate appearance and scoring sensitivity

Used 200 prior-only empirical draws to select captain/vice and
bench order on the stable XI. Another 200 draws from the same
historical pool scored those alternatives with exact FPL autosubs,
captain fallback and deductions. The experiment is exploratory.
It tests scoring sensitivity while fixing the XI and does not
test calibrated start probabilities, expected minutes or joint
outcome predictions. Scenario variance is not real-world uncertainty.

Neither origin changed its stable captain/vice. A tied bench order
produced zero incremental simulated points. GW13 policies had
89.76 mean and 69 at the 10th percentile. GW14 hold had 83.05
mean and 61 at the 10th percentile, against 86.855 and 66 for
the free move. Hold lost to that move in 72% of shared draws.
The empirical model uses uncalibrated independent player draws.

The checked official bootstrap on 3 December 2026 at 09:27 IST
identified GW12 as the latest checked round. Both GW13 and GW14
were unfinished and unchecked. No same-origin realized net,
captain or bench comparison could be calculated. There is no
independent interval for realized decisions and no candidate
qualifies for promotion.

The next outcome audit should settle existing GW13 and GW14 archives
once checked. A later independent decision comparison should predeclare
same-resource continuous trajectories after the reserved trials.
Use verified earlier appearances to fit a calibrated selection model
and score next-round starts, minutes, 7+ outcomes, captain fallback,
autosubs, hits and cumulative net on matched, frozen legal choices.
Keep input gaps and provisional rounds explicit. Preserve the stable
policy until the independent outcomes warrant replacement.
