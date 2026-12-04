# Minutes and outfield fixture components

## Earlier-round minutes comparison

Run `python -m research.tools.minutes_decision_replay /tmp/fpl-event-sources --download`.
The target cohort is GW7–12 of 2023/24 through 2025/26, distinct
from the GW13–38 targets in the completed 70-week decision replay.
These earlier matches contributed history to other research. They
are an exploratory cohort, without a claim of untouched validation.
The pinned completed-match mirror has no independent publication
time and the kickoff-cutoff proxy is unchanged.

Compare a positional start/minutes distribution, last three
same-club and position fixtures with three positional pseudo-labels,
and a longer prior blending up to seven additional fixtures
with positional shrinkage. The longer variant uses five
pseudo-labels from this player/position mixture. Start,
substitute and nonappearance stay in separate histogram bins.
Estimate each forecast before using the target row. No manager,
injury, club competition or all-competition workload is inferred.
Exclude retrospective scoring cases with a missing outcome, changed
team or position, or multiple fixture rows in the target round.

| Season | Matched player rows | Position minutes MAE | Recent-three MAE | Longer-role MAE | Start Brier short / long |
| --- | ---: | ---: | ---: | ---: | --- |
| 2023/24 | 4,277 | 34.53 | 22.54 | 18.48 | .113 / .102 |
| 2024/25 | 4,019 | 35.73 | 23.37 | 18.88 | .120 / .105 |
| 2025/26 | 4,475 | 33.72 | 21.31 | 16.96 | .105 / .091 |

The points arms are Recent Five, fixed half-life EWMA, and the
two usage estimates mixed 80/20 with Recent Five. The 20% component
uses expected minutes times observed points per minute. Fall back
to Recent Five if no positive minutes support that rate. Both usage
arms improve points MAE among 60+ minute players in every season,
and worsen MAE among actual 7+ scorers in every season.

| Season | Decision weeks | Recent Five | EWMA | Recent-three usage | Longer-role usage |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023/24 | 5 | 236 | 235 | 244 | 244 |
| 2024/25 | 6 | 221 | 206 | 221 | 221 |
| 2025/26 | 6 | 254 | 278 | 254 | 250 |

The common hypothetical squad is redrawn from prior minutes only.
Use the existing legal formation, captain, vice and substitution
logic from the fixed-squad replay and retain each weekly decision.
This covers selection and scoring without a verified price or
ownership path. The tiny earlier cohort shows why a better
minutes model need not improve decisions. Start, appearance,
60+ Brier scores, score error by realized cohort, and paired
decision intervals are recorded in the artifact. Retain Recent Five.

## Fixture-level outfield forecast

Run `python -m research.tools.outfield_fixture_preview`. The
existing verified player/fixture membership, checked event labels,
and shrunk venue/club rates yield 365 outfield players and 1,825
supported fixture rows. The prototype reports fixed expected
minutes, partially shrunk goals, an xA-derived assist proxy,
clean-sheet points and shrunk defensive-contribution points.
Center the venue-and-opponent attack adjustment on actual verified
historical exposures. Apply it once to scoring rates. Keep missing
opponent support neutral. Manager and workload effects need
eligible evidence. Cards and bonus remain unsupported. The assist
proxy is not a calibrated FPL-assist forecast.

Return per-fixture components before aggregation. A verified blank
inside the capped calendar contributes zero, a double sums both
included fixtures, and unresolved fixture components remain
unknown. Later cycles must distinguish partial capped doubles
from full-Gameweek totals before scoring operational decisions.
This preview provides only components. It has not been used to
optimize transfers, captaincy, or chip opportunities.

Next: seal a fresh common-resource minutes comparison after
the existing prospective reservations. Test whether usage
helps top scorers and actual points before integrating outfield
components. Keep the recent-save keeper benchmark. Additional
verified injury, manager, workload and market data remain necessary
for transfer and strategic chip conclusions.
