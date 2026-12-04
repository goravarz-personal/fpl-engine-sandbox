# Outfield score and decision sensitivity

Run `python -m research.tools.outfield_decision_sensitivity`.
The scoring extension reuses matched official lineup and event
receipts. It emits a start probability and expected minutes per
fixture. Appearance points are the probability of positive minutes
plus the probability of reaching 60 minutes. Goals retain the
shrunken goals/xG estimate. In the scored arm, assists now use
historical official FPL assists shrunk by position and minutes.
The separate xA proxy never enters the total. Venue and opponent
adjustments remain centered on verified prior player exposure.

The model applies the existing position goal and clean-sheet values,
and the season's defender concession deduction. Defensive
contribution estimates use recorded official scoring-point events
with a position prior. Cards, bonus and set-piece status do not have
verified future context. Those effects remain in one historical
unmodeled residual, computed by removing the replaced components
from the Recent Five points. This residual is uncalibrated and does
not isolate penalty responsibilities or bonus prediction.

Join the exact known fixture IDs before aggregation. A fully
covered blank contributes zero. A fully covered double sums both
fixtures. A double cut off by the club cap, or a fixture with an
unknown component, has no complete numeric model score. The
comparison can explicitly fall back to the baseline. The archived
GW14 optimization itself is one fixture per club each round.

## Common-resource decisions

Use one existing hypothetical state, the same purchase prices,
bank, rules and official availability. Repeat at one, three and
five fixtures. Compare Recent Five, a longer-role minutes blend,
the original simple opponent benchmark and the scored outfield
arm. Keep goalkeeper forecasts identical. Hold preserves two free
transfers for the next deadline. The free alternative uses up to
one and carries the state returned by the optimizer.

All paths use fixed ownership after the first action. The optimizer
picks weekly XIs and includes the selected first-week captain
bonus and any current hit. Later captain bonuses, automatic
substitutions, future price changes, transfers and chips are
outside this projection. Cross-score the same XI and first captain
under each forecast vector at each horizon. Unlike the outfield
arm's per-fixture forecasts, the other challengers change only GW14
and share the champion's decayed future projection.

Recent Five and longer-role minutes select 4 → 87 and captain 295
at all horizons. Both opponent-adjusted arms select 184 → 52 and
captain 366 for GW14. The outfield arm selects 161 → 183 over five
matches while the opponent benchmark selects 161 → 52. The
immediate Recent Five free path scores 87.00 under its own vector
and 53.76 under the outfield vector. The outfield immediate plan
scores 85.75 and 55.17 under those vectors respectively. The large
level disagreement leaves calibration unresolved.

When one hit is allowed, Recent Five takes a four-point hit at
three and five matches. The outfield arm uses only the free move
at either horizon. The optimized five-match outfield path scores
242.93 versus 236.80 for the Recent Five paid path when cross-scored
under the outfield vector. The Recent Five forecast reverses that
order, 297.50 versus 307.49. These results cannot determine whether
a real hit or chip pays off. Future repurchases, free-transfer
rollover and chip opportunity costs still require independently
validated fixture forecasts and subsequent eligible resources.

## Minutes decision attribution

Run `python -m research.tools.minutes_attribution`. This is an
accounting decomposition from the unchanged early-round replay.
It neither fits nor validates a new minutes model.

| Season | Longer usage XI change in points | Captain delta | Autosub delta | Net delta | XI / bench disagreements |
| --- | ---: | ---: | ---: | ---: | --- |
| 2023/24 | +5 | 0 | +3 | +8 | 2 / 3 |
| 2024/25 | −2 | 0 | +2 | 0 | 1 / 1 |
| 2025/26 | −4 | 0 | 0 | −4 | 1 / 3 |

Neither blend changed the captain or vice across the 17 eligible
weeks. The longer-history estimate reduced minutes error but
worsened realized 7+ point error in all three seasons. The
20% conversion from expected minutes to points per minute
can alter marginal XI and bench choices without improving premium
selection. The archive lacks timestamped role changes and verified
position competition. The decomposition cannot identify a causal
delay after tactical, injury or manager changes.

## Evidence gates

GW13/GW14 still have no eligible settled outcomes at this checkpoint.
No strict historical or prospective prediction evidence exists for
this comparison. Recent Five remains champion. Next, independently
seal comparable per-fixture vectors and verified lineup/context
receipts, compare forecast scale and top scorers, then evaluate
replanning and chip preservation under carried legal resources.
