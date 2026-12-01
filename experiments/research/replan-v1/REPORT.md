# Multi-deadline transfer counterfactual

At each origin, start with the common continuing free-only squad, its
purchase prices, available cash, and banked transfers. All three policies
have an empty chip inventory. Paid, free and hold differ only at the
origin. Thereafter each branch solves its own free-only decision with the
same incoming forecasts and availability rules. Match only windows
settled fully for all three branches. The weekly CSV records gross and net
points, deductions, transfer counts, bank, banked transfers and market
value including cash. Market value uses current prices and does not measure
liquidation proceeds.

The forecast budget is three or five games per club, including all matches
in the immediate Gameweek, inserted into up to eight calendar weeks.
Outcomes settle in complete calendar Gameweeks, reported over one, three
and five weeks. Later blank or double Gameweeks can make these different
from three or five club matches. The retrospective fixture sequence
comes from a final calendar without verified as-of versions. This isolates
a decision mechanism with a shared scenario schedule and lagged scoring
inputs. It cannot validate predeadline historical performance. The test
periods have also already been observed and results cannot promote a policy.

```sh
python -m fpl_engine.replan_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/replan-v1
python -m unittest discover -s tests -p test_replan_research.py
```

Use `--season 2025-2026` or `--season 2026-2027` to isolate the solver
runs, with separate output directories. Tests cover identical later
forecast inputs and differing carry squads, hit-inclusive scoring and
exclusion of unmatched windows.

## 2026/27 observed sample

Only GW10 qualified for a paid comparison. The three- and five-game
planning variants chose identical paths for this origin. Immediate net
was 76 paid, 80 free and 66 hold, including a four-point deduction on the
paid path. After independently replanning GW11, the two-Gameweek net
totals were 110 paid, 110 free and 96 hold. The paid path spent one extra
transfer across these two deadlines. The origin was too late in the
observed sample to supply complete three- or five-Gameweek windows.
These are two planning configurations for one event, not independent
replications. The 2025/26 solver has a separate run.

## 2025/26 observed sample

For five-game planning, paid versus free averaged −18.33 net points
over nine immediate comparisons, −23.38 over eight complete three-week
comparisons and −20.67 over six complete five-week comparisons. For
three-game planning, paid versus free averaged −19.13 across eight
immediate comparisons and −30.14 across seven three-week comparisons.
There are no fully settled five-week windows for the three-game
variant. One five-week paid path (GW30 origin) beat free by two points
but trailed the hold path by three. Overlapping opportunities and the
two planning configurations share match outcomes. Sums are descriptive
paired effects and cannot be interpreted as a season total.
