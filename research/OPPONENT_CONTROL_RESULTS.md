# Controlled opponent and rotation results

Run `python -m research.tools.opponent_exposure --controlled` to
reproduce the archived four-vector data. A is Recent Five. B and C
differ only in their exposure denominator, as specified in
OPPONENT_CONTROL_DESIGN.md. D is the unchanged fd04107 reference.

| Origin | Verified exposure rows | Complete common player inputs | B/C forecasts differing | B/C top-20 overlap | Projected 7+ A/B/C/D |
| --- | ---: | ---: | ---: | ---: | --- |
| GW13 | 1,246 / 1,549 | 98 | 36 | 20 | 6/6/6/7 |
| GW14 | 1,246 / 1,246 | 387 | 211 | 17 | 8/6/8/7 |

B and C use 70 fit fixtures at GW13 and 80 at GW14. The exposure
receipts are overlapping cohorts. Compared with A, both B and C
change GW13 GK/DEF/MID/FWD counts of 0/12/21/3. GW14 counts are
13/62/113/23 for B and 13/62/112/23 for C. Complete vectors,
buyable rankings and top 7+ candidates are retained in the JSON.
GW13 has no common archived initial ownership state.

| GW14 plan | Transfer | Captain / vice | Bank | Immediate points from A / B / C / D |
| --- | --- | --- | ---: | --- |
| A | 4 → 87 | 295 / 31 | £16.5m | 87.00 / 85.72 / 85.13 / 84.36 |
| B | 161 → 52 | 295 / 31 | £13.0m | 86.50 / 86.35 / 85.47 / 85.84 |
| C and D | 161 → 52 | 366 / 31 | £13.0m | 85.75 / 86.25 / 85.67 / 88.02 |

B and C have identical XI, bench, cash and transfer flexibility.
The isolated exposure change switches only their captain. All
paths carry one free transfer and allow 2,380 legal single swaps
at the archived prices. The common held-squad 5-club-match XI
tail adds 217.24 points to A's path and 216.16 to B/C/D's path.
Under A, combined immediate and tail projections are 304.24,
302.66 and 301.91 for A/B/C respectively. The artifact preserves
all cross-scores. These are frozen-input projections with no later
trading or vice/autosub scoring. The gap between original D and
C forecasts is larger than their decision difference, which is zero
on this archived origin. No parameters were selected to improve
GW13/GW14 decisions.

## Starts and rotation coverage

Run `python -m research.tools.rotation_coverage`. The GW14 origin
retains 80 receipt-gated starting lineups across 40 fixtures. There
are 58 consecutive same-manager league pairs across 20 clubs.
All have more than 72 hours between league kickoffs. They average
2.02 changed starters, with 13 formation changes. Missing subsequent
minutes are retained as unknown. The kickoff gap omits cup and
international load, and the sample cannot estimate short-rest effects.
The descriptive rows were available at the GW14 origin. They do not
establish when every report was first public for earlier predictions.

Next, capture full competition schedules and dated participation
before and after a genuine three-day turnaround. Evaluate last-start
and recent-minutes baselines against a lineup-reliability model on
new eligible outcomes and only then measure vice and bench effects.
Defer further opponent formula changes pending independently checked
evidence. Preserve the existing paired protocol and Recent Five.
