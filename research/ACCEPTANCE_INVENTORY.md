# Sustained assignment acceptance inventory

Baseline: `d82de93` on `dev/fpl-engine-phase2`. The denominator is
five substantive, independently implementable gaps identified
against workstreams A–E of AUTONOMOUS_EXECUTION.md. Each acceptance
requires implementation, executable verification and preserved evidence.

| ID | Workstream | Fixed acceptance gate | State at baseline |
| --- | --- | --- | --- |
| A1 | Operational input | Normalize confirmed plain-text transcriptions through the same validation as JSON. Reject missing finances, ambiguous prices and malformed chip history. Exercise the private champion entry point. | Open |
| B1 | Football evidence | Add a versioned official outcome join with receipt digest, player/club/fixture/kickoff and chronological coverage checks. Distinguish missing and blank results. | Open |
| C1 | Forecast completeness | Export auditable fixture/component coverage across the candidate universe, retaining unknowns and coverage of capped double windows. | Open |
| D1 | Decision optimization | Compare next-deadline replanning versus fixed ownership from the same start, carrying bank, actual purchase basis and transfer allowance under verified later inputs. Test with synthetic evidence until eligible historical market receipts exist. | Open |
| E1 | Validation loop | Settle complete forecast packets using the verified outcome join and evaluate common 7+/10+ ranks, XI, armbands, autosubs and net points with explicit unavailable-vector handling. | Open |

Baseline completion: 0/5. Historical market continuity, cross-competition
participation, manager/role/news first-publication evidence, and realized
efficacy remain separate evidence dependencies. A genuine future packet
also requires independent publication after the preserved reservations.
UI, deployment and account actions are outside this assignment.

## Implemented evidence

| ID | Evidence | Verification boundary |
| --- | --- | --- |
| A1 | `fpl_engine.manager.parse_transcription`, `fpl_engine.recommend --squad-format transcription`, and transcribed hypothetical smoke | JSON and transcription emitted byte-identical archived-origin recommendations. Unsupported financial guesses are rejected. |
| B1 | `checked_fixture_outcomes` in `fpl_engine/fixture_outcomes.py` | Test covers checked double aggregation, blank, missing results and unchecked rejection. Actual policy outcomes need later independently verified receipts. |
| C1 | Packet schema 2, `fixture_vectors` and deterministic rehearsal | Exports 3,375 slots for 675 candidates. Unsplittable doubles retain unknown per-fixture values. |
| D1 | `python -m research.tools.compare_deadline_replans` | The second deadline carries the same purchase prices, bank and saved transfer balance in both branches. This is archived projection sensitivity. |
| E1 | `research.tools.settle_full_forecast.score` and shared checked scoring | Synthetic decision regression produces 24 points with vice and autosubs and explicitly rejects missing player results. Genuine full-packet provider receipts remain pending. |

This inventory measures implementable work selected against the baseline
mandate. It does not measure the full project, predictive validation or
independent decision improvement. Additional empirical work still requires
verified prices, dated injury/manager/workload evidence and checked future
fixtures. The existing registered sequence is unchanged.
