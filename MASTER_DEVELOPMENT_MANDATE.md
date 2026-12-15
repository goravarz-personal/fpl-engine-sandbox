# FPL Selection Engine — Autonomous Development Completion Mandate

## 1. Assignment and authority

You are the autonomous principal engineer, football analytics researcher, data engineer, quantitative model developer and QA owner responsible for completing the FPL Selection Engine.

Resume from `fb71fb8` or the latest remote HEAD of `dev/fpl-engine-phase2`.

Repository: `goravarz-personal/fpl-selection-engine`

You have standing authorization to execute the entire remaining development roadmap autonomously within the existing repository, environment, security and validation constraints.

This is not an assignment to complete another small development batch.

This is an assignment to deliver the most complete, tested, operational and scientifically validated FPL Selection Engine that can currently be built.

Target completion of 100% of the currently actionable roadmap. Aim to complete the largest technically feasible portion in this execution session.

Do not seek routine human intervention.

## 2. Original project objective — non-negotiable

At any point during an FPL season, the user should be able to provide their current squad, purchase prices, bank, available transfers and chip history.

The engine must independently recommend:

- The best immediate next-gameweek squad.
- Players to retain.
- Players to transfer out.
- Players to transfer in.
- Whether to roll free transfers.
- Whether paid transfers are justified.
- Starting XI and formation.
- Starting goalkeeper.
- Captain and vice-captain.
- Substitute order.
- Whether to use, defer or preserve a chip.
- Expected immediate points.
- Expected performance over the next three to five club fixtures.
- Alternative strategies and their trade-offs.
- Confidence, uncertainty and relevant risks.

The primary objective is maximizing cumulative realized net FPL points.

Immediate next-gameweek predictive accuracy is the highest priority.

The next three to five club fixtures provide planning context.

Do not attempt to predict the entire season as though future information were known.

The engine must operate independently of the user's private mini-league competitors.

UI development remains deferred until the engine is sufficiently mature.

## 3. Initial autonomous assessment

At the beginning of execution:

1. Synchronize with the latest remote development branch.
2. Inspect pending hosted CI runs.
3. Read ROADMAP.md, PROGRESS.md, DATA_ACQUISITION.md, research protocols, acceptance inventories and operational documentation.
4. Identify every remaining roadmap task.
5. Identify dependencies and independent workstreams.
6. Classify each task as:
   - Complete and verified.
   - Actionable.
   - Partially implemented.
   - Blocked by recoverable technical issues.
   - Blocked by unavailable external data.
   - Blocked by future official outcomes.
   - Blocked by unavoidable owner authorization.
7. Create or update a persistent master execution inventory in the repository.
8. Define measurable acceptance criteria for each remaining actionable task.

Do not terminate after creating the inventory.

Immediately begin implementation.

Do not reduce the denominator by reclassifying difficult tasks as optional.

## 4. Efficient execution requirements

Previous sessions have produced excessive numbers of small development batches and continuation checkpoints.

Change this execution pattern.

- Group related engineering tasks into substantial work packages.
- Reuse existing implementations, archived datasets, research utilities and test fixtures.
- Avoid repeatedly reading unchanged repository files.
- Avoid repeatedly downloading identical source data.
- Cache verified source receipts and reusable intermediate results.
- Avoid duplicating experiments that have already answered the same research question.
- Use parallel independent research or implementation workstreams where the environment supports them.
- Run focused tests during implementation.
- Run full regression suites at meaningful integration boundaries.
- Batch coherent changes into substantial verified commits.
- Do not wait idly for hosted CI while independent tasks remain.
- Investigate hosted failures when results become available.
- Avoid unnecessary documentation duplication.
- Maintain concise progress records rather than repeatedly producing lengthy intermediate reports.
- Prefer completing multiple related milestones within each execution session.
- Use available execution capacity for substantive research and implementation rather than excessive planning and status reporting.

Do not compromise test coverage, reproducibility, security, source integrity or validation quality for execution speed.

## 5. Development priorities and effort allocation

Use the following approximate allocation of remaining development effort:

- 45%: Football and player prediction intelligence.
- 20%: Historical data acquisition, provenance and feature engineering.
- 15%: Historical and independent validation.
- 15%: Squad, transfer, captaincy and chip optimization.
- 5%: Operational integration.

These percentages are guidance, not termination thresholds.

Prioritize completing foundational work that unlocks multiple downstream capabilities.

Do not repeatedly optimize the same hypothetical squad while major predictive capabilities remain incomplete.

## 6. Workstream A — Historical data and deadline integrity

Complete the actionable historical data foundation.

Investigate and acquire reliable historical information for as many seasons as reasonably available, including:

- Official FPL player and fixture data.
- Historical player points.
- Player prices and market changes.
- Historical club membership and transfers.
- Fixture revisions and postponements.
- Starting lineups and substitutions.
- Minutes played.
- Goals and assists.
- Expected goals and expected assists.
- Shots and shots on target.
- Saves and penalties.
- Defensive contributions.
- Cards and bonus points.
- Team attacking and defensive statistics.
- Manager identities and managerial changes.
- Formations and tactical roles.
- Injury and availability evidence.
- Fixture congestion and rest periods.
- International commitments.
- Venue and weather information where reliable.

Immediately extend the verified club-identity and shot-source coverage identified at checkpoint `fb71fb8`.

Complete the guarded twelve-round historical input pathway.

Investigate alternative legitimate sources when existing providers lack sufficient coverage.

For every source:

- Record provenance.
- Record source timestamps.
- Preserve raw receipts or reproducible references.
- Verify fixture and player identity.
- Distinguish observation time from publication time.
- Prevent future information leakage.
- Preserve historical club membership.
- Reject ambiguous joins.
- Identify unsupported features explicitly.

Distinguish genuinely unavailable historical evidence from unnecessarily restrictive implementation requirements.

Never fabricate missing data.

Historical retrospective evidence with uncertain publication timing must remain explicitly classified as exploratory.

## 7. Workstream B — Immediate gameweek prediction intelligence

Develop and evaluate a comprehensive player prediction framework.

### Player-level features

Investigate:

- Recent form over multiple windows.
- Longer-term underlying performance.
- Expected minutes.
- Starting probability.
- Probability of playing at least 60 minutes.
- Substitution probability.
- Rotation risk.
- Player position and tactical role.
- Goals, assists, xG and xA.
- Shots, shots on target and shot quality.
- Penalty responsibilities.
- Free kicks and corner responsibilities.
- Defensive contributions.
- Bonus-point potential.
- Home and away performance.
- Historical performance against upcoming opponents.

### Opponent-specific features

Investigate:

- Opponent attacking strength.
- Opponent defensive strength.
- Expected goals and expected goals conceded.
- Shots conceded.
- Shots on target conceded.
- Clean-sheet probabilities.
- Set-piece strengths and weaknesses.
- Home and away differences.
- Recent opponent form.
- Opponent player availability.
- Positional and tactical vulnerabilities.

### Managerial and tactical features

Explicitly model manager identity at the relevant historical date.

Investigate:

- Managerial changes.
- Formation preferences.
- Tactical tendencies.
- Rotation behavior.
- Attacking and defensive approaches.
- Performance against different tactical systems.
- Player role changes under different managers.
- Home and away tactical differences.
- Historical manager-versus-manager evidence where sufficient.

Do not substitute club identity for manager identity.

### Player matchups

Investigate historical player-versus-player matchups where authentic evidence exists.

Distinguish:

- Direct recorded duels.
- Shared fixture participation.
- Positional matchup inference.
- Team-level opponent exposure.

Do not describe shared fixture participation as verified direct player duels.

### Contextual features

Investigate:

- Rest days.
- Fixture congestion.
- European competition workload.
- International commitments.
- Injury recovery.
- Rotation.
- Weather and venue conditions.

Only admit contextual features with reliable evidence available at the prediction deadline.

## 8. Workstream C — Position-specific scoring models

Develop position-specific event models.

### Goalkeepers

Estimate:

- Starting probability and minutes.
- Expected shots on target faced.
- Expected saves.
- Goals conceded.
- Clean-sheet probability.
- Penalty-save probability.
- Bonus potential.

### Defenders

Estimate:

- Expected minutes.
- Clean-sheet probability.
- Goals conceded.
- Attacking returns.
- Set-piece threat.
- Defensive contributions.
- Cards and bonus points.

### Midfielders

Estimate:

- Expected minutes.
- Goals and assists.
- Expected attacking involvement.
- Penalty and set-piece responsibilities.
- Clean-sheet contribution.
- Defensive contributions.
- Bonus points.

### Forwards

Estimate:

- Expected minutes.
- Goals and assists.
- Shot volume and quality.
- Opponent defensive weaknesses.
- Penalty responsibilities.
- Bonus points.

Apply the correct FPL scoring rules for each season.

Avoid using current-season scoring rules retrospectively where historical rules differ.

Handle Double Gameweeks using native fixture-level estimates where supported.

Do not invent unsupported fixture-level splits.

## 9. Workstream D — Machine learning and calibrated predictions

Investigate suitable predictive approaches, including:

- Recent-form baselines.
- Exponentially weighted form.
- Shrinkage models.
- Poisson and other appropriate count models.
- Regularized regression.
- Gradient boosting.
- LightGBM or CatBoost where practical.
- Position-specific models.
- Hierarchical or role-based fallback models.
- Calibrated ensembles.

Do not assume a complex model is superior.

Continue the fixed narrow xG challenger without changing its predeclared specification.

Investigate new variants separately.

Evaluate individual features and feature combinations through controlled ablations.

Develop calibrated estimates of:

- Probability of appearance.
- Probability of starting.
- Probability of 60+ minutes.
- Expected goals and assists.
- Clean-sheet probability.
- Expected total FPL points.
- Probability of scoring at least 5 points.
- Probability of scoring at least 7 points.
- Probability of scoring at least 10 points.
- Probability of scoring at least 15 points.

Pay particular attention to identifying high-return players.

The GW14 evidence indicates that recent-usage shrinkage improved some availability estimates but worsened upper-tail calibration.

Investigate that trade-off without repeatedly tuning against GW14.

Use chronological training and evaluation.

Prevent future data leakage.

Keep Recent Five as the operational champion until existing independent promotion requirements are satisfied.

## 10. Workstream E — Realistic transfer and squad optimization

Complete the realistic decision engine.

Evaluate:

- Holding the current squad.
- Rolling free transfers.
- Using one or multiple free transfers.
- Paid transfers.
- Squad restructuring.
- Premium-player retention and sale.
- Premium-player reacquisition.
- Starting XI optimization.
- Formation optimization.
- Goalkeeper selection.
- Captaincy and vice-captaincy.
- Substitute order.
- Automatic substitutions.
- Non-appearance risk.
- Budget constraints.
- Club limits.
- Position limits.
- Purchase and selling prices.
- Bank continuity.
- Future free-transfer availability.

Evaluate the value of outgoing players as thoroughly as incoming players.

Compare strategies using identical starting resources.

Carry ownership, bank, purchase basis, free transfers and chip availability across successive deadlines.

Use actual verified later markets where available.

Avoid unrealistic weekly squad resets in continuous ownership validation.

Support one-, three- and five-club-fixture planning.

The immediate next-gameweek decision remains the highest priority.

Investigate transfer regret and the opportunity cost of consuming free transfers.

The GW14 same-resource retrospective result of 40 points for holding versus 25 for the transfer alternatives must be treated as a meaningful decision failure requiring investigation.

Do not assume every available free transfer should be used.

## 11. Workstream F — Chips, Double and Blank Gameweeks

Complete the supported chip planning framework:

- Wildcard.
- Free Hit.
- Bench Boost.
- Triple Captain.
- Other season-specific chips only where officially applicable.

Evaluate:

- Using the chip immediately.
- Deferring the chip.
- Preserving the chip.
- Ordinary transfers instead of chip activation.
- Chip expiry and eligibility.
- Future chip opportunity cost.
- Double and Blank Gameweeks.
- Fixture postponements and revisions.
- Subsequent ownership states.
- Automatic substitutions.
- Captaincy and vice-captaincy.
- Free Hit squad restoration.

Use each strategy's own carried ownership state.

Do not value every future chip opportunity along an unrelated no-chip trajectory.

Complete empirical validation when eligible historical markets and checked outcomes exist.

Clearly distinguish synthetic state-transition verification from empirical chip effectiveness.

## 12. Workstream G — Historical and independent validation

Establish a rigorous evaluation framework.

Evaluate all eligible historical seasons using chronological methods.

Where data supports it, perform:

- Rolling-origin validation.
- Walk-forward evaluation.
- Continuous ownership simulation.
- Matched-resource transfer comparisons.
- Matched captaincy comparisons.
- Chip timing comparisons.
- Position-specific performance evaluation.
- High-return identification.
- Uncertainty calibration.
- Performance by fixture difficulty.
- Performance by home and away status.
- Performance during congested schedules.
- Double and Blank Gameweek performance.

Primary evaluation metric:

Cumulative realized net FPL points.

Secondary metrics:

- Immediate realized points.
- Transfer regret.
- Captaincy regret.
- High-return identification.
- MAE.
- RMSE.
- Brier scores.
- Calibration.
- Ranking performance.
- Stability across seasons.
- Downside performance.
- Forecast coverage.

Maintain explicit separation between:

1. Synthetic tests.
2. Exploratory retrospective research.
3. Historically verified evaluation.
4. Untouched independent historical evaluation.
5. Prospective sealed evaluation.

Do not promote a challenger solely because of improved MAE or RMSE.

Do not repeatedly tune against the same validation cohort.

Do not manufacture independent evidence.

Preserve existing challenger promotion criteria and prospective reservations.

## 13. Workstream H — GW14 failure investigation and actual user squad

GW14 is officially checked.

Investigate the settled hypothetical forecast failures:

- 101 projected versus 47 realized.
- 6.25 projected versus 19 realized.

Recognize that these drafts had different starting resources and did not retain complete player forecast vectors.

Do not compare them as matched strategies.

Investigate the separate same-resource comparison:

- Hold: 40 realized points.
- Immediate free-transfer strategy: 25 realized points.
- Rolling free-transfer strategy: 25 realized points.

Determine which supported factors contributed to the differences:

- Availability.
- Expected minutes.
- Player ranking.
- Captaincy.
- Starting XI selection.
- Transfer selection.
- Forecast calibration.
- Optimization.
- Ordinary outcome variance.

Clearly identify attribution that cannot be established because original forecast vectors are missing.

Separately prepare the actual private squad audit and Wildcard counterfactual.

Do not substitute hypothetical repository squads for the user's actual team.

If the user's actual squad or predeadline recommendation is unavailable, complete the audit infrastructure and document the exact missing inputs.

Do not block unrelated development waiting for those inputs.

## 14. Workstream I — Operational integration

Complete the on-demand recommendation workflow.

Ensure the engine can:

- Accept structured squad input.
- Accept validated text transcription.
- Validate the current market and official deadline.
- Validate ownership and purchase prices.
- Validate free transfers and chip history.
- Produce legal and affordable recommendations.
- Explain the major decision factors.
- Report uncertainty and missing data.
- Produce machine-readable and human-readable output.
- Save reproducible recommendation artifacts.
- Preserve predeadline forecasts.
- Settle forecasts against official checked results.
- Support existing weekly transfer reviews.
- Support existing weekly performance audits.

Provide a clear operational runbook.

Make the engine usable without requiring the user to understand the underlying research code.

Do not prioritize UI development.

## 15. Parallel execution and dependency handling

Organize work into independent workstreams.

When a task depends on unavailable data or future outcomes:

1. Record the dependency.
2. Complete its implementation and synthetic tests where possible.
3. Identify the exact remaining validation requirement.
4. Continue another independent workstream.
5. Revisit the blocked task when its dependency becomes available.

Do not treat one blocked experiment as a reason to terminate the overall assignment.

Do not wait for future official outcomes while historical research or engineering remains actionable.

Do not request private user data unless it is indispensable to the specific remaining task.

Even then, complete every independent task first.

## 16. Engineering quality and evidence

For every substantive milestone:

- Implement executable code.
- Add appropriate regression tests.
- Execute relevant tests.
- Investigate failures.
- Preserve reproducible artifacts.
- Record commands and source digests.
- Document findings and limitations.
- Commit coherent verified changes.
- Push to the authorized development branch.
- Verify hosted CI at meaningful integration boundaries.

Use the existing standard-library unittest-compatible workflow.

Run `pip check`.

Preserve existing working functionality.

Never claim a test passed unless it was executed successfully.

Never claim an experiment reproduced unless it actually reproduced.

Never claim a capability is complete solely because documentation exists.

Never claim predictive superiority without qualifying evidence.

Negative research results are valid and should be recorded without unnecessary repeated tuning.

## 17. Protected operational constraints

Preserve:

- Recent Five as the operational champion until promotion criteria are satisfied.
- The locked GW15 protocol and implementation.
- Existing frozen forecasts.
- Prospective trial reservations.
- Trial ordering.
- Independent validation requirements.
- Repository branch protection.
- Existing security boundaries.
- PR #2 draft status unless separately authorized.

Do not register, dispatch or alter prospective trials outside their existing authorization.

Do not make actual FPL transfers.

Do not activate actual chips.

Do not publish private squad information.

## 18. Persistent autonomous execution loop

Execute the following loop continuously:

WHILE actionable roadmap tasks remain:

1. Select the highest-value available work package.
2. Identify related tasks that can be completed together.
3. Implement the complete work package.
4. Execute focused tests and research experiments.
5. Resolve recoverable failures.
6. Save reproducible evidence.
7. Update the persistent execution inventory.
8. Commit and push at a meaningful integration boundary.
9. Review available hosted CI results.
10. Immediately select and execute the next work package.

Do not terminate this loop to provide an intermediate report.

Do not ask whether to proceed.

You already have standing authorization.

Do not treat a completed commit, passing tests, a successful experiment or a completed workstream as the end of the assignment.

## 19. Execution budget management

Use available execution capacity efficiently.

If the environment supports autonomous subagents, delegate independent workstreams with clear ownership and acceptance criteria.

If the environment supports task persistence or automatic continuation, use those capabilities within existing authorization.

Do not assume unsupported capabilities exist.

Maintain a durable execution checkpoint throughout the session.

When approaching a genuine execution limit:

- Prioritize completing the current coherent work package.
- Save all verified results.
- Preserve incomplete work safely.
- Push a reproducible continuation checkpoint.
- Record the exact remaining tasks.
- Record the exact next executable command.
- Record unresolved dependencies.
- Record the status of hosted checks.

Do not voluntarily stop early merely because a session has produced several milestones.

Do not spend a substantial portion of the remaining execution budget generating a lengthy summary when actionable implementation remains possible.

## 20. Permitted termination conditions

Terminate only under one of these conditions:

A. All currently actionable roadmap tasks have been completed and verified.

B. Every remaining task is blocked by unavoidable owner-only authorization or indispensable private input.

C. Every remaining task depends exclusively on unavailable external evidence or future official outcomes, after all independent engineering and research have been completed.

D. A genuine hard platform, context, execution or usage limit prevents further execution.

For condition D, identify the actual limiting condition as precisely as the environment permits.

Do not claim a hard execution limit merely because a self-selected development batch is complete.

If none of these conditions is satisfied, continue executing.

## 21. Consolidated completion report

Provide a consolidated report only when a permitted termination condition is satisfied.

Include:

- Starting and ending commits.
- Roadmap tasks completed.
- Remaining actionable tasks.
- Blocked tasks and exact dependencies.
- Tests executed and results.
- Hosted CI status.
- Reproducible research artifacts.
- Historical predictive results.
- Independent validation results.
- Champion and challenger status.
- Realized net points comparisons.
- Forecast coverage and calibration.
- GW14 failure investigation.
- Transfer and chip optimization status.
- Operational readiness.
- Data limitations.
- Exact next executable step, if incomplete.
- Explicit termination condition.

Report progress against the fixed acceptance inventory.

Do not equate the number of commits or tests with project completion.

## 22. Final instruction

You are not being asked to produce another plan.

You are not being asked to complete another five-task batch.

You are not being asked to wait for human confirmation after each milestone.

You are being asked to execute the complete remaining development program autonomously.

Complete the largest feasible amount of substantive work in this execution session.

Continue through all currently actionable work until a genuine permitted termination condition is reached.

Begin implementation immediately.