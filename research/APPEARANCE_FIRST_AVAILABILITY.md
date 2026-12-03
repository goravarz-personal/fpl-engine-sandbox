# First-availability and captain fallback audit

The fresh official FPL bootstrap at 09:50:25 IST on 3 December
2026 had SHA-256
`77541c7d2466529a3b730452182e81e372bb96edbb62d404545682c1c8a621cf`.
GW13 and GW14 both had `finished=false` and `data_checked=false`.
GW14 remained the official next event. No genuine archive is
eligible for settlement. The frozen pair at GW13 binds one common
starting state. The GW14 budget-hold comparison uses a different
hypothetical draft. None of these older freezes retains a full
player forecast vector. Even after settlement, an absent frozen
vector cannot support player MAE, RMSE or predicted top-7+ recall.

## Strict chronological coverage

| Earlier round | Unique checked player-fixture labels | Earlier labels retained before its deadline |
| --- | ---: | ---: |
| GW8 | 669 | 0 |
| GW9 | 670 | 0 |
| GW10 | 672 | 0 |
| GW11 | 674 | 0 |
| GW12 | 675 | 0 |

The GW13 cohort has 3,360 labels. The GW14 cohort's 2,691 keys are
a complete subset. There are 3,360 distinct keys and zero
overlap changes in starts, minutes or points. Earliest *retained*
timestamps for the GW8–12 outcome labels are on 1 December.
These labels are admissible as history for the later captured
origins. They do not prove earlier release or support fitting as
of any GW8–12 cutoff. There are zero independently eligible
chronological holdout targets. Keep the existing fixed settings
in a3d8c44 and wait for subsequent verified outcomes. Calibration,
Brier, log loss, minutes errors and category-level outcome
comparisons are unmeasured.

Thirty retained GW9–11 manager and lineup context receipts first
arrived on 1 December. Ten GW12 match-context receipts arrived
on 30 November. These do not supply chronologically eligible
training inputs for the earlier GW8–12 test. They may inform
future as-of contexts only with verified club and player identity.
Two distinct Wayback queries for the GW12-era bootstrap and GW11
event feed returned HTTP 503. The Common Crawl season-era fixture
index timed out. No historical price or fixture release path was
admitted for further continuous ownership experiments.

## Captain fallback without independent player draws

For the stable archived XI, examine all 110 ordered captain pairs
when every starter has a single current fixture and verified
prior FPL appearance labels. Use each player's last five
Gameweeks of observed fixture scoring and appearance. Conditional
on these empirical marginals, couple the captain's no-show mass
with either the worst or best vice scoring outcomes. The resulting
bounds describe queueing of fallback under unknown dependence.
They leave sampling uncertainty in the marginals unresolved and
do not estimate future joint outcomes.

| Origin | Stable captain / vice | Captain observations | Prior 7+ scores | Empirical captain bonus bounds |
| --- | --- | ---: | ---: | ---: |
| GW13 | 295 / 4 | 5 | 4 | 9.40–9.40 |
| GW14 | 295 / 31 | 4 | 3 | 9.75–9.75 |

Maximizing the lower bound returned the stable pair at each
origin. There were zero prior captain nonappearances in these
tiny samples, so the intervals collapse. This is a limitation
of the empirical distributions, not evidence that no-show risk
is zero. There was no realized benefit, independent captain
calibration or bench-order evaluation. No change to the stable
recommendation is supported.

Reproduce without recording a forecast:

```sh
PYTHONPATH=. python research/tools/appearance_eligibility.py
PYTHONPATH=. python research/tools/captain_dependence.py
```

Next obtain the first later official receipt with checked GW13
results and score the frozen matched decisions. Use any eligible
held-out usage labels to compare the fixed appearance models.
Before any future captain or bench policy trial, predeclare it
after the existing reservations and track shared realized
appearance, lineup and FPL scoring outcomes.
