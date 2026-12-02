# Synthetic chip opportunity cost

The three equally weighted scenarios put a double, a blank or rotation
after the decision to play a chip immediately, keep it for the next
round or skip it. At later deadlines, every branch can reoptimize using
the same newly revealed projected points. Chip and transfer accounting
uses the 2026/27 saved-transfer and persistence behavior. All four chips
start with the same legal squad, budget and ledger across alternatives.

| Chip | Now mean | Defer mean | Never mean |
| --- | ---: | ---: | ---: |
| Wildcard | 99.33 | 97.33 | 97.33 |
| Free Hit | 94.67 | 97.33 | 97.33 |
| Bench Boost | 109.33 | 106.67 | 97.33 |
| Triple Captain | 100.33 | 102.00 | 97.33 |

Retaining Triple Captain pays in the synthetic double. With rotation,
immediate Bench Boost earns 84 versus 76 deferred. An immediate Free Hit
can lose downstream flexibility when the temporary acquisition expires
and the free-transfer count is preserved. These are illustrative net
point calculations. Scenario weights and player outcomes are synthetic,
so none of the timings is a live recommendation.

```sh
python -m fpl_engine.chip_scenarios
```
