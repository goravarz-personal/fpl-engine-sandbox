# Autonomous Execution Charter — FPL Selection Engine

**Status:** Standing execution mandate for development on `dev/fpl-engine-phase2`. This document does not authorize deployment, GitHub Actions scheduling, real FPL actions, expenditure, or overriding existing prospective reservations.

**Primary objective:** Maximize **realized cumulative net FPL points** independently of other FPL managers. Optimize the *immediate next Gameweek* first; use **3–5 upcoming club matches** for rolling planning with declining confidence. A full-season deterministic prediction is not a valid objective.

## 0. Read and resume

At the start of **every** Codex execution:
1. Read `AGENTS.md`, `CHARTER.md`, this document, `ROADMAP.md`, `PROGRESS.md`, `SUPERVISOR.md`, `research/CAPABILITY_AUDIT.md`, and `research/task-queue.json`. Read relevant research protocols and operational runbooks before editing.
2. Inspect `git status`, current branch, local commits, upstream, PR #2 and CI. Preserve uncommitted work, including interrupted experiments. Never destructively reset or clean without an independently verified safe copy. Fetch and fast-forward or reconcile remote additions; no force pushes.
3. Determine the **next highest-value executable tasks**, not merely the first task labeled incomplete. Prefer work that closes functioning or measurable quality gaps. Record any new dependency in the task queue and immediately proceed to another independent task.
4. Resume the current implementation checkpoint rather than repeating completed studies or recreating a repository.

At the **end of every completed milestone**, checkpoint meaningful code and evidence, run checks, push a verified commit, inspect hosted CI, reread `SUPERVISOR.md` for new instructions, select the next runnable task, and **continue in the same Codex execution**. Do **not** stop or solicit a fresh user prompt merely because a milestone passes or a paper/report was produced.

If a Cloud execution terminates, the next execution follows this charter to resume at the last verified checkpoint. Keep checkpoints small enough to survive Cloud loss, but do not confuse checkpoint frequency with user-facing completion.

## 1. 80%-completion mandate

Aim to complete **at least 80% of remaining independently implementable engineering and research-infrastructure acceptance criteria** across all workstreams in one sustained assignment **if available runtime and resource limits permit**. This is a target, not a claim that one Codex session can run forever.

**Do not** count speculative features, new tests alone, new commits, documentation pages, experimental models, or unverifiable data as completion. Distinguish:
- **Implemented and tested:** functioning feature with reproducible acceptance tests.
- **Historically evaluated:** reproducible retrospective study with explicit provenance and leakage limits.
- **Strictly validated:** inputs and outcomes independent of the target with verifiable point-in-time eligibility.
- **Prospectively proven:** immutable predeadline prediction with independent publication evidence and subsequently checked official outcomes.
- **Blocked on time/evidence/owner:** requires future fixtures, unavailable provider history, authenticated authorization, secrets or deployment approval.

80% can apply to **implementable engineering criteria**, not to future prospective evidence or proven prediction improvement. Publish a baseline inventory and percentage with a *fixed, finite denominator*; do not manufacture progress by splitting easy tasks or removing hard ones. Record the remaining 20% and blockers explicitly. Revisit the percentage when the inventory changes.

Keep this execution autonomous: after completing a task, select the next runnable task and execute it. Only ask the owner when a real external decision or permission is essential and no independent work remains.

## 2. Priority workstreams and acceptance criteria

### A. Stable operational engine — P0 always

Maintain a tested private on-demand squad-to-recommendation CLI throughout development. It must:
- Accept official 15-player identities, purchase/sale basis, bank, free transfers, eligible chips and user constraints; validate gaps and reject invalid combinations.
- Identify official next deadline and newest checked/provisional Gameweek, refresh player/fixture/availability/price data from permissible sources, and never treat unchecked results as final.
- Produce transfers in/out, no-transfer/hold alternative, legal XI/formation, captain and vice, ordered bench, chip use-vs-preserve assessment, immediate gross/net expected points, 3–5 club-game outlook, costs/bank and uncertainty.
- Enforce hard confirmed absences fixture by fixture (including returns, blanks, doubles and substitutes), player/club limits, purchases and sale prices, rollover/hits, chip inventories and season-specific scoring.
- Include output provenance and useful human-readable explanation; remain read-only. Document and test screenshot/plain-text-to-JSON input conversion without inventing unknown user financial/ownership inputs.
- Preserve **Recent Five as operational champion** until independent promotion criteria are satisfied. Maintain a known-good smoke-test fixture for any substantive change.

**UI, mobile app, hosting and ChatGPT integration remain DEFERRED** until this engine is independently ready and the owner separately asks for them.

### B. Football and historical input pipeline

Seek and validate as-of player, club, fixture and manager records. Prioritize sources directly useful for immediate outcomes:
- Verified eligibility, prior role, expected starts/minutes, substitutions, rotation and injury/suspension/return timing;
- Player finishing, shots/xG, chance creation/xA and **actual FPL assists** (do not conflate), goal involvement, clean sheets, goalkeeper saves/conceded, defensive contributions and bonus;
- Opponent strength and style, home/away, player-vs-club history, actual direct duel evidence when identifiable, manager tenure/lineups/formations/tactical response;
- Penalty and set-piece ranks, squad competition, signing/transfer news, congestion, all competitions, international duty, rest/travel, verified venue and weather;
- Double/blank fixture mapping, dated market prices, season rule changes and availability.

All joins require identity, fixture, timing, coverage and missingness checks. Distinguish missing from zero, proxy from direct link, event occurrence from historical availability, and unverified provider publication from independently established as-of provenance. Do not invent source coverage or repeatedly probe known dead endpoints without a new reason.

When a source is inaccessible, implement a versioned adapter/schema and test with legitimate available samples, record the blocked evidence, then advance independent tasks. Do not treat missing features as a reason to idle.

### C. Forecasts and high-return discrimination

Build auditable, per-fixture, position-aware points/components; aggregate correctly for complete double and blank Gameweeks and reject incomplete capped totals as fully covered. Test fixtures after selection cutoff for leakage.

Research:
- Reliable start, appearance and conditional minutes distributions, including current role/manager transitions and shrinkage;
- Goal, actual FPL assist, clean-sheet, saves, conceded goals, defensive scoring, bonus and other season-relevant components with explicit fallback for unsupported data;
- Opponent/home-away adjustment with measured exposure denominators and no double counting;
- Recent Five, EWMA, longer-window/position-prior baselines, appropriate event models and calibrated probability/distribution challengers;
- High-return 7+/10+ identification, top-20 ranks, captains, tails, expected returns and bias by position/appearance status, not merely aggregate MAE;
- Common-player forecast scale, especially top-ranked player compression and nonappearance weighting. **Never mechanically rescale to match the champion.**

Use chronological experiments, position baselines, paired cohorts, proper calibration metrics and decision outcomes. Freeze experiment definitions before running new validation. Keep already-observed cohorts classified as exploratory; do not recycle them as untouched holdouts. Prefer modest models that earn decision points.

### D. Joint FPL decision optimization

Implement and test lawful:
- Immediate XI/formation, captain/vice, ordered bench, automatic substitutions and no-shows;
- Free/paid transfers, sale/purchase price basis, bank and transfer rollover, paid-hit tradeoffs, player limits and available inventory;
- Realistic rolling 3–5 **club matches** with fixture-specific predictions, BGW/DGW and replanning at next deadline;
- Wildcard, Free Hit, Bench Boost, Triple Captain, chip inventory and timing opportunity costs;
- Joint uncertainty, correlations/club outcomes and sensible robustness controls, with explicit estimates rather than implied certainty.

Compare under **identical start ownership, prices, bank, FT, season rules, chip history, fixture horizons, legal constraints and future continuation policy**. If ownership after first action is fixed, label it that way; do not claim a continuous strategy. Evaluate rolling paths with realistic later updates and opportunity cost as soon as verifiable inputs exist. Use bounded exact oracles for small test cases, scalability benchmarks and runtime reports.

### E. Genuine validation and learning loop

Retain immutable deadline inputs, model source revision, full eligible player/fixture vectors, ownership/prices/resources, chosen/legal alternatives, prediction distributions/components, provenance hashes and an independently observed predeadline publication receipt. Treat local rehearsal receipts as non-independent.

On officially **finished and data-checked** rounds only, settle without rewriting old forecasts:
- Player MAE/RMSE, bias, calibration, top-7+/10+ precision/recall and candidate coverage;
- XI, captain/vice, bench/autosubs, chips, transfers, gross and **net** realized points;
- Same-resource champion-vs-challenger paired deltas, uncertainty, hit opportunity cost, contributions and across-week cumulative net;
- Distinguish decisions that were identical despite improved forecast MAE from true realized decision gains;
- Never retroactively reconstruct absent frozen vectors or claim historical settlement for hypothetical revised decisions.

Do not register a new forecast trial ahead of existing reserved trials. Wait for independently verified eligible capture and checked results to assert prospective superiority. In the meantime continue all independent research and engineering.

## 3. Execution scheduler: mandatory internal loop

Maintain a machine-readable task queue with fields: id, workstream, fixed acceptance condition, dependencies, provenance need, expected impact on realized points, estimated engineering effort, state, evidence and blocking condition.

Within a sustained Codex session:
1. Build a **finite acceptance inventory** covering all above workstreams, score tasks by expected point impact / executable effort while respecting dependencies and protections.
2. Work through **batches of substantive deliverables** (not one paper per execution). A batch may combine football data, model code, evaluation and decision integration.
3. For each task, implement → test → reproduce → compare champion → categorize evidence → checkpoint → proceed.
4. Every meaningful batch: run full local suite, `pip check`, artifacts' byte reproduction, operational Recent Five smoke test; push and verify hosted CI. If CI fails, diagnose and fix before advancing dependent work. Do not announce an unverified pass.
5. Periodically measure fixed-denominator engineering acceptance completion, not just test count. Report succinctly at actual milestones or critical blockers, not every tiny tweak.
6. Stop voluntarily only when: (i) available workstreams are genuinely exhausted/blocked with specific evidence; (ii) a necessary explicit owner authorization is required for the next dependent action; or (iii) the active compute/usage budget is exhausted. Before stopping, preserve work, record the exact resume command/task and all remaining runnable items, and state the reason accurately.
7. When interrupted, the next session resumes from the task queue and repository, without needing a new research prompt.

Do not interpret this charter as permission to use unbounded cloud resources, bypass tool limits or create paid services.

## 4. Protected frozen evidence and external actions

**Hard invariants:**
- Preserve every historic frozen forecast and checked settlement byte-for-byte.
- Preserve locked GW15 pinned code revision, guarded manual workflow, window and ordered reservations. No unapproved live dispatch, new scheduled forecast or conflicting registered prospective trial.
- Keep PR #2 **draft**. Do not merge, force push, rewrite protected branches, relax repository protections or activate/deploy a workflow.
- No actual FPL transfers, captain/chip changes or authenticated FPL account actions.
- No leakage of private ownership, credentials, tokens or user financial data into public repository, artifacts or evidence.
- No external spending or scope escalation without express owner approval.
- The installed public sandbox/evidence acceptance and code for full-vector forecast rehearsal do **not** establish authorization for a new production capture.

If a genuine independent slot is unavailable, build tested tooling and move to another task. Do not request permission again simply to do read-only historical research.

## 5. End-of-run report format

Only provide a substantive summary at major accepted milestones, a material failure or a real external blocker:
1. Current branch SHA, PR and CI status;
2. Engineering acceptance inventory: fixed total, completed, percentage and remaining items;
3. Features integrated into stable engine vs research-only, with exact smoke-test status;
4. Quantitative champion/challenger **realized** comparisons and separately projected/exploratory results;
5. Data evidence and outstanding quality limitations, especially what cannot be tested until future rounds;
6. Next **three executable tasks** and exact resume checkpoint;
7. Clear reason if execution stopped.

Aim to complete 80% of remaining implementable work in one sustained assignment when resources permit. The user should not have to write a new prompt for every incremental code change.
