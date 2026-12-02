# Joint chip and transfer sensitivity

A three-week exploratory replay of 2026/27 GW9–11 uses observed archive
outcomes, earlier archived points only and a flat 1–3 GW score at each
origin. The two chip policies start with the same £100m total resources,
one free transfer and empty hypothetical chip ledger under source-backed
2026/27 rules. The separate policy adds scoring chips to a normal
selection. The joint policy can optimize the squad for Bench Boost or
the XI for Triple Captain. Both allocate chip timing identically in
form, with different candidate scores.

| Policy | Net | Transfers | Hits |
| --- | ---: | ---: | ---: |
| Free transfers, no chips | 168 | 3 | 0 |
| Separate scoring-chip objective | 177 | 7 | 0 |
| Joint scoring-chip objective | 188 | 7 | 0 |

Both chip variants used Triple Captain in GW9, Wildcard in GW10 and
Bench Boost in GW11. The 11-point difference came entirely from
the GW11 Bench Boost. Opening inventory is hypothetical, the planning
window omits the later value of chips, and only one use of each chip
was observed. This is a decision-mechanism sensitivity result.

```sh
python -m fpl_engine.chip_research artifacts/migration/legacy/FPL-Core-Insights-main/data configs/official-2026-27.json artifacts/research/chip-new
```
