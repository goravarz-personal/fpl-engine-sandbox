# Venue and opponent component sensitivity

The source-only GW13/GW14 bundles contain 120 finished, data-checked
league fixture scores each. Their overlapping score and structured
context cohorts are shared history. The current check found zero
eligible GW8–12 holdout targets. The 3,360 unique prior usage labels
and 2,691-label subset remain admissible only at their respective
retained GW13/GW14 origins. See APPEARANCE_FIRST_AVAILABILITY.md for
the retained archive-probe evidence and exact limits.

The diagnostic starts with Recent Five. Split club scoring/conceding
rates by venue and shrink each toward the corresponding league rate
with five prior-equivalent matches. Project team goals from the
club's attack rate multiplied by the opponent's venue concessions
ratio. For player points use just that opponent ratio on the
recent goal/assist component to avoid multiplying by own-team attack
twice. Apply the Poisson clean-sheet ratio under the opposing
attack adjustment to recent clean-sheet points. Use FPL position
scoring, leave saves, minutes, bonus and other points alone, and
fall back to the baseline on missing or ambiguous history. The
settings specify an untuned sensitivity check. Previous club and
player identities cannot be reconstructed where current snapshot
membership is ambiguous. The scope is single fixtures and blanks.

| Origin | GK forecasts changed | DEF | MID | FWD | Largest absolute change |
| --- | ---: | ---: | ---: | ---: | ---: |
| GW13 | 14 | 71 | 126 | 24 | 1.03 |
| GW14 | 13 | 62 | 113 | 23 | 1.54 |

All 20 clubs have prior league rest and a subsequent seven-day
league fixture count at both origins. This excludes cup matches,
international duty and travel. The checked official player rows
contained zero prior appearances against the upcoming opponent
at either origin, so player-versus-club is unsupported in these
samples. The archived bootstrap contains 66 ranked penalty players,
72 ranked direct-free-kick players and 92 ranked corner/indirect
players at both origins. The ranks are source observations and do
not establish execution or historical role transitions.

The 40 structured match receipts were rechecked for all 120 raw
source digests, timing gates and alignment with the FPL fixture ID,
clubs and kickoff. They yield 80 team reports with eleven starters
across 20 clubs. Among 58 successive same-manager pairs, 13 changed
formation and 50 changed starter sets. These describe past lineups,
without identifying the causes of changes, manager tenure, expected
opposing lineups or genuine individual duels. First historical
availability earlier than the retained receipts is unestablished.

This study changed player ranks and left GW13/GW14 forward 295 at
the top of the forward rankings. No checked outcome was available for
either origin at the checkpoint. Rank movement does not establish
forecast accuracy, captaincy value or realized net points. No policy
changes are eligible for promotion. The next test requires a fresh
eligible same-input origin with predeclared fixed settings, followed
by paired evaluation of 7+ returns, captaincy and legal decisions.

Reproduce from the repository root with
`python -m research.tools.opponent_components`. The diagnostic JSON
includes archive digests, coverage, team rates and ranking results.
