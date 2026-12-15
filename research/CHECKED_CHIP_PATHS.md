# Checked two-market chip and transfer replay

Run `python -m research.tools.checked_chip_paths` from the repository root.
The committed output is `experiments/diagnostics/gw13-14-checked-chip-paths.json`.

The replay starts from one hypothetical £100.0m Recent Five draft and
does not reset the squad or bank between GW13 and GW14. Every choice uses
the corresponding digest-bound official market and a single-week
forecast objective. The second market must have been captured after the
first deadline. The comparison includes an ordinary free-transfer path,
the option to take one paid hit beyond available free transfers, and
each possible single-chip date. Choosing a chip is part of the policy,
with no after-the-fact optimization on realized results. Points and player
appearance outcomes are loaded only after planning every path.

The scored active squad and the carried squad are recorded separately.
A Free Hit restores the previous acquisition bases and cash while
preserving the chip ledger. A Wildcard preserves the new squad and
cash. Bench Boost and Triple Captain settle against the ordinary
carried squad and apply their specific scoring rules, including vice
fallback and ordered autosubs. The output retains actual captured
buy prices, basis-adjusted sale proceeds and free transfers. Strict
settlement and the existing same-round kickoff revision audit are
reported separately. Missing labels prevent a cumulative score.

| Path | GW13 net | GW14 net | Two-week net |
| --- | ---: | ---: | ---: |
| Free only | 49 | 38 | 87 |
| Allow one paid hit | 49 | 38 | 87 |
| Wildcard in GW13 | 49 | 29 | 78 |
| Free Hit in GW13 | 49 | 29 | 78 |
| Triple Captain in GW13 | 55 | 38 | 93 |
| Wildcard in GW14 | 49 | 45 | 94 |
| Free Hit in GW14 | 49 | 45 | 94 |
| Triple Captain in GW14 | 49 | 44 | 93 |
| Bench Boost in GW14 | 49 | 48 | 97 |

The comparator found no legal GW13 Bench Boost with complete
projections under its free-transfer policy. No ordinary move actually
required a hit under the paid-hit allowance. Both settlement modes
produced the same counts. An early Free Hit scored the same as an early
Wildcard in this sample even though their ownership carried differently.

These are retrospective realized results from two market dates, using
a newly drafted hypothetical squad. They provide an executable check on
calendar freshness, transfer pricing, chip restoration, scoring and
ownership continuity. The two-week horizon does not measure the
opportunity cost of spending a chip later in the season. Independent
empirical validation and operational promotion remain open. Recent Five
and the existing authorized trial schedule are unchanged.
