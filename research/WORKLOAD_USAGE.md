# Workload, starts and minutes

Reproduce with `python -m research.tools.workload_usage`. The output
is archived-origin research. It contains position-level projections
and a chronology-gated evaluation report.

## Acquisition and coverage

| Source | Admitted coverage and limits |
| --- | --- |
| Official FPL fixtures, events and bootstrap | League kickoff spacing for 20 clubs at both origins, with zero clubs at 72 hours or less. Checked official player-fixture labels supply starts and minutes. Both archived origins carry 199 nonempty news fields whose source-reported timestamp precedes the deadline. These are current snapshot observations, without a longitudinal injury or suspension ledger. |
| Retained structured PL matches | 40 fixtures and 80 match-side lineup reports, with substitutions and provider player mapping. Of the 58 consecutive same-manager transitions, none is at 72 hours or less. League receipts are not an all-competition calendar. |
| EFL and FA calendars | EFL Carabao Cup fixture/results and FA Cup fixtures returned proxy CONNECT 403. Zero verified minute or lineup rows admitted. |
| UEFA fixtures/results | UEFA Champions League route returned proxy CONNECT 403. Zero admissible club European workload records. |
| Club fixture calendars | Arsenal fixture route returned proxy CONNECT 403. No club-to-competition population or travel inference. |
| International event history | The pinned StatsBomb Euro 2024 final supplies 29 players with timed position stints under provider identities. No season-linked FPL identity/availability join is established. No national appearances, travel or absences are imputed in these origins. |

A competition fixture list alone cannot establish actual appearances,
minutes or absences. Store a verified source and capture digest with
each workload bundle. Join provider player identity and competition
fixture ID only after checking the mapping to the FPL player, fixture,
club and season. Keep publication separate from receipt, and require
receipt strictly before the original decision deadline. Timestamped
minutes are positive evidence of workload. Missing records stay
unknown. Match spacing is kickoff-to-kickoff, not elapsed recovery
after the final whistle.

## Research variants

A is the position distribution. B shrinks the last verified fixture
selection/minutes observation with three position pseudo-labels. C
uses the last five instead. These estimate start, any appearance,
zero minutes, starter minutes and substitute selection/minutes without
a separate availability heuristic. D requires a verified played
cross-competition fixture within 72 hours of the upcoming kickoff
and at least five predeadline same-position positive-workload labels.
It shrinks toward the recent-player distribution. D falls back to C
for missing or sparse evidence. Manager-specific parameters are
deferred pending verified short-turnaround samples and continuity.
The raw competition-to-FPL identity adapter remains a dependency.
The normalized intake assumes a trusted identity-resolved source.

| Origin | Checked prior usage labels | Forecast rows | Mean minutes A / B / C / D | D activated |
| --- | ---: | ---: | --- | ---: |
| GW13 | 3,360 | 675 | 29.23 / 29.20 / 29.20 / 29.20 | 0 |
| GW14 | 2,691 | 675 | 29.17 / 29.16 / 29.15 / 29.15 | 0 |

The input samples overlap. The later receipt yields zero eligible
GW13 target rows. The benchmark is wired for position-level Brier,
log loss, calibration and minutes errors on matched checked targets.
There is no realized estimate of accuracy, workload value or FPL
decision gain. Recent Five remains operational. Next, obtain a
recipient-verifiable cup or European workload capture with player
identity, minutes and a predeadline receipt for a short turnaround.
Fit only on dated historical workload flags and checked subsequent
minutes before testing independent new origins and bench/captain value.
