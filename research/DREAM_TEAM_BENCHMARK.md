# Immediate Gameweek Dream Team benchmark

Run `python -m research.tools.dream_team_benchmark` from the repository
root. The report uses the retained public GW13 and GW14 deadline
archives. Its two decision arms use Recent Five and the existing
fixed minutes-conditioned scoring distribution. Each arm drafts the
best immediate XI plus a captain under identical constraints. The
unrestricted XI ignores price and club quota and uses vice fallback
but has no bench. The £100m option selects 15 under position, price
and club quotas and settles the ordered bench and vice fallback.
Neither public draft incurs transfer hits or spends a chip.

Forecasts and plans are computed before checked player outcomes are
loaded. Settlement uses the verified same-round kickoff revision
audit. A cohort oracle sees only reconciled outcomes for buyable
players in the archived universe. It reports an achievable plan and
an optimistic upper bound. Equality certifies the cohort optimum.
Missing outcomes are explicit. Given each selected squad, all legal
starting formations and outfield bench orders are evaluated for
selection regret, with captain and vice bonus chosen on the same XI.

| Round | Dream XI, Recent Five / challenger | £100m squad, Recent Five / challenger | Checked-cohort optimum, XI / £100m |
| --- | ---: | ---: | ---: |
| 13 | 48 / 48 | 51 / 51 | 132 / 132 |
| 14 | 34 / 34 | 40 / 44 | 157 / 157 |

These are retrospective results on previously observed rounds. The
difference in GW14 does not validate promotion or value in continuous
ownership. The report includes checked-cohort top-20 ranking and
7+/10+/15+ hits, position errors, captain and lineup/bench regret,
and the share of certified hindsight points captured.

Optional actual-ownership evaluation requires an owner-confirmed
private squad JSON for the correct archived Gameweek. Use
`--private-ownership` and `--private-output` together with both paths
outside the repository. The tool compares the existing advice
engine's immediate transfer and legal chip alternatives. It writes
the result to a new private file. No actual owner input was supplied
or used in the public benchmark.

The private mode also settles the hold action and each feasible proposed
action on identical checked labels. It computes exact lineup, bench and
armband hindsight within each post-action squad with its own chip and
hits. The highest such score covers only the proposed action set. The
comparison stays unknown when a relevant action lacks checked player
outcomes. No prices, ownership or private reports enter public artifacts.
