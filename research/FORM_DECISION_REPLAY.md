# Fixed-squad Recent Five versus EWMA

The interrupted implementation, output and StatsBomb match metadata
survived in the original workspace. The replay now preserves its
weekly formation, XI, captain, vice, bench and substitutions, and
attributes actual reported points. Run
`python -m research.tools.form_decisions /tmp/fpl-event-sources --download`.

The two policies share one new 15-player squad each round. Select it
by reported prior minutes using prior positions and last-observed
club identity with positional quotas and a three-per-club cap. Apply
the existing four-round-half-life EWMA or Recent Five only to XI
and armband decisions. The forecast and selection routines receive
only prior rows. Evaluate officially defined substitutions and vice
fallback using completed mirror outcomes. Drop a paired week when
any owned outcome is missing. The source market, current club changes
and true deadline publications remain unverified, so no historical
affordability, transfer or continuous ownership performance is tested.

| Season | Weeks | Recent Five total | EWMA total | EWMA minus RF | Wins/losses/ties | XI / captain / autosub deltas |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 2023/24 | 22 | 1,126 | 1,114 | −12 | 7/6/9 | +5 / −13 / −4 |
| 2024/25 | 24 | 1,154 | 1,172 | +18 | 9/8/7 | −23 / +28 / +13 |
| 2025/26 | 24 | 1,253 | 1,270 | +17 | 9/10/5 | +16 / +9 / −8 |

Eight weeks failed the matched coverage gate. EWMA leads 3,556 to
3,533 overall, with 25 wins, 24 losses and 21 ties. All three
descriptive 95% four-origin circular block intervals for mean
per-week gain include zero. The three season totals range from −12
to +18. No independent predictive or decision promotion is supported.

Zero-minute labels account for roughly 59–63% of the scored common
forecast rows. EWMA reduces aggregate, actual starter and 60+ minute
MAE in every season while increasing zero-minute MAE in all three.
Its error among actual 7+ point players increases in two seasons
even as the observed count of 7+ and 10+ hitters in the predicted
top 20 rises in all three. The rank pool is set before observing
results and missing top-20 outcomes are counted separately.
Two distinct cohorts are used. The player metrics admit matched prior
and target rows, while the decision sample requires complete outcomes
for all 15 team members.

## Goalkeeper decisions and sources

On the same synthetic owned pairs, fixing the starter at the
prior-minutes leader gave 72/107/92 points, compared with 84/82/80
under Recent Five. All totals apply a goalkeeper fallback when the
chosen keeper did not appear. The pair is redrawn each week. There
is no measured fixture-specific decision gain, and these observations
do not supply independent evidence across overlapping pairs.

Use `python -m research.tools.keeper_shot_evidence /tmp/fpl-keeper-shot-source /tmp/fpl-event-sources/2025-26/merged_gw.csv`
for the newly joined coverage and model benchmark. Two separately
published archives join on fixture teams, London kickoff and score.
The 2025/26 evidence provides team total shots and shots on target
for 378 of 380 fixtures. For 737 full-match goalkeeper starts,
the archived player identity, club, time and opponent agree and
saves do not exceed the team opponent on-target count. Twelve
inconsistent saves rows and two fixture mismatches are withheld.
Team totals are not individual event attributions.

The 2015/16 StatsBomb match provides a separate direct-link check.
Of 33 shot events, eight carry on-target outcome labels and all
eight link reciprocally to an opposing keeper in the lineup
(two keepers, seven save actions and one conceded-shot action).
Own goals and non-shot concessions are outside this check.
No modern player mapping or predeadline publication is implied.

The preliminary modern save benchmark conditions on full starts.
Among 627 admitted keeper outcomes, the opponent/venue-adjusted
forecast slightly worsens saves and save-point MAE versus the simple
recent mean. These archives do not validate a clean-sheet probability,
a starting-probability model or an acquisition recommendation.
Predeclare a fresh goalkeeper forecast with verified shots evidence
after existing reservations. Use the simple recent keeper baseline
until there is evidence for the extra opponent feature.
