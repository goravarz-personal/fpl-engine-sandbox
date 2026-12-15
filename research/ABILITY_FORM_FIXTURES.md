# Ability, form and fixture-level goalkeeper estimates

## Three-season exploratory replay

Reproduce with
`python -m research.tools.ability_form_backtest /tmp/fpl-event-sources --download`.
The pinned public mirror and exact source hashes are verified in code.
The source inventory and receipt limitations are in DATA_ACQUISITION.md.

Four fixed methods predict each target before using its result.
Recent Five is the last five prior observations. The alternatives
use up to 12, use a four-Gameweek exponential half-life over up to 12,
or shrink the last five realized outfield goal rates toward the
player's older xG per minute with 450 pseudo-minutes. Use up to
seven older observations for that prior. Expected minutes in
the last arm are the player's recent average. Never fit a target
fixture or a nominally prior fixture too late for the retrospective
cutoff. Allow a four-hour buffer after each prior kickoff and require that
buffer to end before a cutoff one day before the first target kickoff. This is a chronology proxy, with
neither actual deadline versions nor independently dated first
publication. Only contemporaneous season-local identities are used.
Prices, availability and archived external xP are excluded.

| Season | Matched outcomes | Recent Five MAE | Twelve | EWMA | Older xG |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023/24 | 19,515 | 1.036 | 1.036 | 1.012 | 1.026 |
| 2024/25 | 18,358 | 1.062 | 1.061 | 1.040 | 1.052 |
| 2025/26 | 19,999 | 1.059 | 1.064 | 1.038 | 1.053 |

EWMA also reduced RMSE at all three origins sets. Longer windows
occasionally increased MAE, though they had the best top-20 7+ hit
counts in 2024/25 and 2025/26. The older-xG adjustment reduced
top-20 7+ counts in 2023/24 (4.35 versus 4.46 per round) despite
lower MAE. Missing target rows are omitted across all variants. The
sample includes published score rows for nonappearances, and the
bottom-20 metric is correspondingly easy. The 78 origins and
58,872 matched rows are exploratory. They establish no evidence
of better transfers or realized continuous net points.

## Fixture-level goalkeeper preview

Reproduce with `python -m research.tools.keeper_fixture_preview`.
It reuses the existing shrunk saves, expected minutes and conceding
benchmarks and evaluates the actual scheduled opponents and venues
over the next five assigned club fixtures. Each row shows the
clean-sheet, save and concession contributions. An unresolved
kickoff carries no numerical component. Blank weeks have no fixture
row and doubles can have two. Saves still use the keeper's own rate
and fixed expected minutes. Bonus, penalty outcomes and the prior
residual are held fixed. These are research forecasts and do not
override availability or recommend acquisitions.

All 22 fully supported keepers have different estimates somewhere
across their five fixtures. Of 231 same-calendar keeper pairs, 65
change projected leader. This quantifies a possible rotation decision
effect from the league calendar, before rule, individual availability
or outcome validation. No outcome was available to settle those
choices. The next test is an independently sealed EWMA/Recent Five
comparison and a separate matched goalkeeper rotation assessment
after reserved trials. Additional opponent shots data are needed
to test fixture-specific saves and calibration.
