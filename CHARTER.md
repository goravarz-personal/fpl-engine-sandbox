# FPL Selection Engine — Master Development Charter and Execution Instructions

Continue from development commit `68fc205` or the latest independently verified successor.

This document defines the project's primary objective, development philosophy, operating model, research priorities and acceptance criteria. All subsequent development must remain aligned with these objectives.

## 1. Primary objective

Build an intelligent, continuously improving Fantasy Premier League Team Selection Engine whose primary objective is to maximize cumulative net FPL points throughout the season.

The engine must operate independently of other fantasy league managers, their squads, rankings or transfer decisions.

We must remain humble about the unpredictability of football. We cannot reliably predict an entire season in advance.

Our focus must be:

- Highest achievable predictive accuracy for the immediate next Gameweek.
- Intelligent rolling planning for the next 3–5 club matches.
- Maximum cumulative net FPL points through realistic squad ownership and decision-making.
- Continuous improvement based on historical evidence and actual prospective results.

Longer-term planning is useful for chips, fixture swings, squad structure, double Gameweeks and blank Gameweeks, but must acknowledge increasing uncertainty.

The ultimate success metric is actual net FPL points, not the number of features, models, tests, commits or infrastructure components.

## 2. Mandatory principle: Always maintain a usable engine

At every stable development checkpoint, the engine must remain capable of accepting a user's current FPL squad and recommending the best possible decisions for the next Gameweek using the best currently validated capabilities.

The user must not have to wait for completion of the entire development roadmap.

Maintain a stable, runnable champion version independently of experimental challengers.

New research, incomplete features, unavailable data sources or pending prospective trials must not make the existing engine unusable.

If a new model is incomplete or fails validation, the engine must fall back to the latest validated champion or a documented, reliable baseline.

This operational capability is an immediate P0 requirement.

## 3. Weekly operational workflow

The engine must support the following workflow on demand.

For example, the user's GW13 squad has already been selected. Once GW13 is completed, the engine must update its information and be capable of recommending the optimal GW14 decisions.

The same workflow must work for every subsequent Gameweek without requiring manual code changes.

### Step 1: Accept the user's current squad

Support a documented input format containing:

- Current 15-player squad.
- Official FPL player identifiers.
- Current purchase prices and selling prices, where available.
- Available bank balance.
- Available free transfers.
- Remaining chips and their eligibility.
- Current Gameweek.
- Previous starting XI, captain and vice-captain, where available.
- Any explicitly stated user constraints.

Support structured JSON or CSV input and document how a squad supplied through a screenshot or plain text can be converted into the canonical input format.

Do not silently guess missing bank balances, selling prices, transfer allowances or chip availability. Request essential missing information or clearly label conditional recommendations.

### Step 2: Refresh the latest completed Gameweek

When the user requests an update after a Gameweek:

- Determine the latest officially completed Gameweek.
- Retrieve and validate actual player points and match results.
- Update appearances, starts, minutes, goals, assists, clean sheets, saves, cards, bonus points and other supported scoring events.
- Update player form and relevant historical features.
- Update player prices, availability, injuries and suspensions.
- Update fixture assignments and the official next deadline.
- Identify upcoming double or blank Gameweeks.
- Update manager, tactical and squad information wherever verified data is available.

Do not assume that a Gameweek has completed merely because its final scheduled match has ended. Distinguish provisional data from officially finalized results.

If the requested Gameweek has not completed, support a clearly labelled provisional analysis where appropriate.

### Step 3: Audit the previous prediction

Where a genuine frozen predeadline prediction exists:

- Compare predicted and actual player points.
- Compare predicted and actual team points.
- Evaluate starting XI, captaincy, vice-captaincy and bench decisions.
- Evaluate recommended transfers against realistic hold and alternative-transfer decisions.
- Separate prediction errors from unexpected injuries, rotation, red cards, penalties and other high-variance events.
- Calculate gross points, transfer deductions and net points.
- Update cumulative performance metrics.

Never reconstruct a historical prediction and present it as a genuine predeadline forecast.

Where no genuine frozen forecast exists, explicitly state that prospective comparison is unavailable.

### Step 4: Analyze the upcoming Gameweek

Using the latest validated champion:

- Predict expected points for every eligible player.
- Estimate expected starts, playing minutes and availability where supported.
- Evaluate opponent-specific performance.
- Evaluate clean-sheet, scoring, assist and bonus-point prospects.
- Identify high-upside players and downside risks.
- Account for all fixtures assigned to the upcoming Gameweek.

Produce the best currently supported prediction even when advanced research features are not yet available.

Clearly disclose which intelligence features were used, which were unavailable and where fallback methods were applied.

### Step 5: Optimize the user's squad

Starting from the actual user-provided squad, evaluate:

- No-transfer strategy.
- Available free-transfer combinations.
- Paid transfers where expected benefits justify the deduction.
- Transfer rollover.
- Starting XI and formation.
- Captain and vice-captain.
- Bench selection and bench order.
- Chip usage versus preservation.
- Immediate Gameweek expected net points.
- Rolling expected net points over the next 3–5 club matches.

Respect official season-specific rules, budget, selling prices, free-transfer allowances, positional constraints, club limits and chip eligibility.

Do not recommend unnecessary transfers merely because they are available.

### Step 6: Produce an actionable recommendation

The output must include:

1. Data freshness and latest completed Gameweek.
2. Model version and capabilities used.
3. Recommended transfers IN and OUT.
4. Transfer cost, remaining bank and free-transfer implications.
5. Recommended starting XI and formation.
6. Captain and vice-captain.
7. Ordered bench.
8. Recommended chip decision.
9. Predicted points for each player.
10. Predicted team gross and net points.
11. Rolling 3–5-match strategy.
12. Alternative strategies and their expected point differences.
13. Key uncertainties, injury risks and rotation risks.
14. Football-specific reasoning supporting the decisions.

The recommendation must be understandable to a human FPL manager.

Never automatically execute transfers, change captaincy or activate chips.

## 4. Maintain three independent development tracks

### Track A: Stable operational engine

Maintain the latest usable champion engine.

This track must support on-demand squad analysis, data refresh, prediction, optimization and recommendation.

Every stable release must pass a practical squad-to-recommendation smoke test.

### Track B: Experimental football intelligence

Develop and evaluate improved data sources, features, predictive models, tactical intelligence and optimization methods.

Experimental changes must not disrupt Track A.

### Track C: Validation and continuous learning

Maintain frozen prospective forecasts, chronological historical experiments, actual-outcome settlement, model comparisons and error analysis.

Promote a challenger only after sufficient independent evidence demonstrates improvement.

## 5. Development priorities and effort allocation

Use the following approximate strategic allocation:

- 35% — Predictive football intelligence.
- 25% — Historical research and model experimentation.
- 20% — Squad, transfer, captaincy, bench and chip optimization.
- 15% — Always-usable engine, weekly updates and performance auditing.
- 5% — Infrastructure and maintenance.

These are strategic priorities, not rigid time quotas.

Avoid spending disproportionate effort on infrastructure, deployment, documentation or evidence transport once those capabilities are sufficiently functional.

Every major development activity must contribute directly or indirectly to improved prediction accuracy, better FPL decisions, practical usability or higher cumulative net points.

## 6. Football intelligence requirements

Develop the following capabilities incrementally, using reliable and temporally valid data.

### Player intelligence

- Recent form across multiple time horizons.
- Long-term historical performance.
- Player-specific performance against upcoming opponent clubs.
- Performance against comparable opposition.
- Home and away performance.
- Expected starts and playing minutes.
- Substitution patterns.
- Rotation probability.
- Injury susceptibility and injury history.
- Recovery and return-to-play performance.
- Consistency and scoring volatility.
- Performance under different managers and formations.
- Position and tactical role changes.
- Penalty, free-kick and corner responsibilities.
- Transfer news and changes in competition for starting positions.

### Player-versus-player intelligence

Study direct and relevant opponent interactions.

For forwards:
- Expected opposing defenders.
- Defensive weaknesses.
- Defensive line and pressing characteristics.
- Historical performance against comparable defenders.
- Chances, shots and scoring opportunities.

For midfielders:
- Opposing midfield and defensive structures.
- Space creation and suppression.
- Possession, pressing and transition opportunities.
- Goals, assists and chance-creation prospects.

For defenders:
- Opposing attackers and team scoring strength.
- Clean-sheet probability.
- Defensive responsibilities.
- Attacking contribution and set-piece threat.

For goalkeepers:
- Clean-sheet probability.
- Expected shots faced.
- Save potential.
- Penalty-save opportunities.
- Opponent shot quality.

Distinguish genuine direct player interactions from shared-match or opponent-team proxies.

### Manager and tactical intelligence

- Historical manager performance.
- Manager performance against specific opponent clubs.
- Manager-versus-manager history.
- Tactical formations and formation changes.
- Pressing intensity and defensive structures.
- Attacking styles and transition strategies.
- Starting lineup tendencies.
- Rotation and substitution patterns.
- Responses to fixture congestion.
- Manager appointments and departures.
- Tactical changes following transfers or injuries.

Study historical performance across seasons where relevant, while accounting for changes in personnel, managers and tactics.

### Team and fixture intelligence

- Team attacking and defensive strength.
- Home and away advantages.
- Recent fixture difficulty.
- Opponent-adjusted performance.
- Expected goals and expected goals conceded where reliable.
- Rest periods and fixture congestion.
- International breaks.
- International duty and travel fatigue.
- European and domestic cup commitments.
- Weather conditions and historically supported performance effects.
- Double and blank Gameweeks.
- Fixture postponements and rescheduling.
- Season-specific incentives and changes in squad priorities.

Do not fabricate data or introduce unsupported assumptions merely to complete a feature.

## 7. Historical research and model development

Study multiple historical seasons to understand:

- Player development and decline.
- Position-specific scoring patterns.
- Manager behavior.
- Tactical matchups.
- Opponent effects.
- Injury and rotation patterns.
- Set-piece opportunities.
- Home and away effects.
- Fixture congestion.
- Double and blank Gameweek strategies.
- Transfer and chip decision effectiveness.

Evaluate appropriate methods including:

- Statistical baselines.
- Position-specific models.
- Regularized regression.
- Poisson and related event-probability models.
- Bayesian methods.
- LightGBM, CatBoost and other justified machine-learning methods.
- Calibrated ensembles.
- Probabilistic simulation and Monte Carlo methods.
- Joint player and team outcome distributions.

Model complexity must be justified by measurable improvements.

Do not assume machine learning is superior to a simple baseline.

## 8. Prediction horizons

Maintain separate evaluation for:

### Immediate next Gameweek

This is the highest predictive priority.

Estimate player points, expected starts, minutes, event probabilities, scoring upside and uncertainty.

### Next 3–5 club matches

Use rolling forecasts to optimize transfers, squad ownership, captaincy and fixture swings.

Distinguish club matches from Gameweeks, particularly during double and blank Gameweeks.

Recalculate the rolling horizon after each completed Gameweek and whenever material information changes.

### Longer-term planning

Use longer horizons primarily for:

- Chip strategy.
- Wildcard planning.
- Fixture swings.
- Squad structure.
- Budget allocation.
- Double and blank Gameweek preparation.

Avoid presenting long-term forecasts with unjustified precision.

## 9. Optimization requirements

Develop realistic optimization for:

- Starting XI.
- Formation.
- Captaincy and vice-captaincy.
- Bench selection and order.
- Automatic substitutions.
- Free-transfer allocation and rollover.
- Paid-transfer decisions.
- Player purchase and selling prices.
- Bank balance.
- Continuous squad ownership.
- Wildcard.
- Free Hit.
- Bench Boost.
- Triple Captain.
- Double and blank Gameweeks.

Evaluate alternative strategies from identical starting resources.

The optimizer must maximize expected cumulative net FPL points while accounting for uncertainty and realistic future decisions.

Do not reset hypothetical squads each week when evaluating continuous ownership strategies.

## 10. Evaluation and promotion criteria

Maintain Recent Five as the provisional champion until sufficient evidence supports replacement.

Evaluate every challenger using:

- Chronological walk-forward validation.
- Independent historical holdouts.
- Genuine prospective predeadline forecasts.
- Identical eligible player universes.
- Identical starting squads and resources.
- Identical official rules.
- Identical information availability.
- Realistic continuous ownership.

Track:

- MAE and RMSE.
- Position-specific prediction accuracy.
- High-scoring player identification.
- 7+ point scorer identification.
- Starting probability calibration.
- Minutes prediction accuracy.
- Captaincy performance.
- Starting XI performance.
- Bench and autosub contribution.
- Transfer effectiveness.
- Chip effectiveness.
- Gross and net FPL points.
- Cumulative net points.
- Downside risk and consistency.

Improved aggregate prediction accuracy does not automatically justify promotion if actual FPL decision quality deteriorates.

Document both positive and negative findings.

Do not cherry-pick favorable historical periods or repeatedly tune models against the same holdout.

## 11. Continuous learning and weekly audit

After each completed Gameweek:

- Settle genuine frozen predictions.
- Analyze prediction errors.
- Identify systematic weaknesses.
- Evaluate the influence of individual features.
- Review missed high-scoring players.
- Review incorrect captaincy and transfer decisions.
- Evaluate alternative strategies using information available at the original deadline.
- Update eligible training data.
- Retrain or recalibrate candidate models where justified.
- Compare candidates with the current champion.
- Preserve all prior predictions and model versions.

Do not automatically promote or retrain the operational champion merely because of one poor Gameweek.

Distinguish learning from random football outcomes and hindsight bias.

## 12. Data integrity and research discipline

Maintain strict separation between:

- Information genuinely available before a prediction deadline.
- Historical information recovered later.
- Exploratory retrospective experiments.
- Synthetic rehearsals.
- Genuine prospective predictions.
- Actual finalized outcomes.

Use reliable official sources where possible.

Track source timestamps, coverage, identity mappings and limitations.

When a data source is unavailable, continue independent workstreams rather than stopping the entire project.

Missing advanced intelligence must not prevent the stable engine from producing a recommendation using validated fallback methods.

## 13. Immediate implementation priorities

Before expanding research further:

### P0 — Verify the always-usable operational engine

Audit the current codebase and identify whether a complete squad-to-recommendation workflow already exists.

Reuse existing components rather than unnecessarily rewriting them.

Provide a documented CLI or equivalent callable interface that supports:

- Squad input and validation.
- Official data refresh.
- Latest completed Gameweek detection.
- Previous prediction settlement.
- Immediate next-Gameweek recommendation.
- Rolling 3–5-match recommendation.
- Machine-readable output.
- Human-readable recommendation report.

Demonstrate the complete workflow using a realistic 15-player historical squad and eligible archived inputs.

Include tests for missing data, provisional results, invalid squads, unavailable players, budget constraints and double GameWeeks.

Do not fabricate a user squad or claim that a historical demonstration is a genuine prospective recommendation.

Make the operational interface available to the development supervisor so that, when the user provides a current squad, the latest validated engine can be invoked without additional feature development.

### P1 — Immediate prediction and captaincy

Prioritize improving the next Gameweek prediction, high-scoring player identification, expected starts, minutes and captaincy.

### P2 — Rolling transfer decisions

Improve continuous squad ownership, transfer rollover, fixture-adjusted planning and realistic 3–5-match optimization.

### P3 — Advanced football intelligence

Expand verified player, opponent, manager, tactical, injury, fatigue, set-piece and weather intelligence.

### P4 — Strategic chip planning

Improve chip timing, double Gameweeks, blank Gameweeks and longer-term squad planning.

These priorities may run in parallel when dependencies permit.

## 14. Preserve existing GW15 commitments

The 675-player hosted rehearsal passed in 158 seconds under the 25-minute job limit.

The live GW15 manual workflow is installed.

Do not repeat completed infrastructure acceptance or runtime rehearsals without a concrete new risk.

Preserve:

- Pinned GW15 revision 661eaa9.
- Original GW15 protocol and six-hour capture window.
- All frozen forecasts.
- Existing prospective trial ordering.
- Recent Five provisional champion.
- Evidence ledger and independent recovery procedures.
- Draft PR #2.

Do not execute the reserved live GW15 forecast until separately authorized.

The general on-demand operational engine must remain separate from the reserved GW15 experimental protocol. On-demand recommendations must not overwrite, impersonate or contaminate frozen trial forecasts.

## 15. Development checkpoint requirements

At every meaningful checkpoint, report:

1. Current development commit and stable champion version.
2. Whether the operational squad-to-recommendation workflow remains usable.
3. Exact instructions for invoking the current usable engine.
4. New predictive capabilities implemented.
5. Measured prediction or decision-quality improvements.
6. Historical and prospective validation results.
7. Cumulative net FPL point comparisons.
8. Tests and hosted CI status.
9. Known limitations and unresolved blockers.
10. Next highest-value research and development activities.

Maintain an updated capability matrix distinguishing:

- Not implemented.
- Implemented.
- Software tested.
- Historically evaluated.
- Independently prospectively validated.
- Promoted into the stable operational engine.

## 16. Execution boundaries

Do not:

- Automatically execute real FPL transfers.
- Automatically change captaincy or activate chips.
- Enable unauthorized production scheduling.
- Dispatch the reserved GW15 prospective forecast without explicit authorization.
- Merge PR #2 without approval.
- Incur unauthorized infrastructure spending.
- Expose private squad information or credentials.
- Alter frozen predictions or locked trial protocols.
- Claim predictive superiority without sufficient evidence.

Continue development autonomously within these boundaries.

Do not stop after completing one small experiment if other approved and independent work remains available.

The immediate deliverable is a demonstrably usable squad-to-recommendation engine, followed by continuous improvement of its predictive intelligence and decision quality.

The guiding question for every development activity is:

Will this make the engine more useful today, improve its ability to predict the next Gameweek, or help it consistently deliver more net FPL points?