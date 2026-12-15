# FPL Selection Engine — Football Intelligence First

Resume from `0f1d839` or the latest verified remote HEAD.

Read MASTER_DEVELOPMENT_MANDATE.md, research/MASTER_EXECUTION_INVENTORY.md, ROADMAP.md and PROGRESS.md.

## 1. Strategic change

We already have an operational FPL recommendation engine, squad optimizer, scoring framework, transfer planner and validation infrastructure.

The principal development objective is now FOOTBALL INTELLIGENCE and immediate next-gameweek predictive accuracy.

Our primary objective is to identify, before the deadline, the highest expected scoring FPL players and select the highest expected scoring legal FPL team for the immediately upcoming gameweek.

We are not attempting to predict the entire season at once.

Allocate remaining development effort approximately as follows:

- 70% football intelligence, data acquisition and predictive modeling.
- 20% predictive experimentation, calibration and independent validation.
- 10% essential optimization and operational integration.

Deprioritize additional long-horizon optimization, UI development, reporting infrastructure and unrelated engineering unless required for immediate prediction quality.

Persist this strategic priority in the repository without removing existing roadmap items or weakening acceptance criteria.

## 2. Build comprehensive football intelligence

Systematically acquire, investigate and model:

### Player intelligence

- Historical performances across multiple seasons.
- Recent 1, 3, 5, 8 and 12-match form.
- Long-term ability versus temporary form.
- Goals, assists, xG, xA, shots, shots on target and big chances.
- Chance creation and penalty-area involvement.
- Defensive contributions.
- Position, actual tactical role and positional changes.
- Starting probability and expected minutes.
- Injuries, suspensions and availability.
- Penalties, free kicks, corners and other set-piece responsibilities.
- Home and away performance.
- Historical performance against opponents.
- Performance against different defensive and tactical systems.
- Changes in performance after transfers or managerial changes.
- Teammate availability and its impact on player opportunities.

### Team intelligence

- Current attacking and defensive strength.
- Opponent-adjusted form.
- Home and away strength.
- Expected goals scored and conceded.
- Shots created and allowed.
- Clean-sheet probability.
- Set-piece strengths and weaknesses.
- Defensive vulnerability by position and attacking channel.
- Pressing, possession, transitions and counterattacking where supported.
- Starting lineup stability.
- Impact of unavailable key players.

### Manager intelligence

- Historical manager identity and verified appointment dates.
- Managerial tenure.
- Preferred formations and tactical systems.
- Starting XI selection patterns.
- Rotation and substitution behavior.
- Player utilization under each manager.
- Tactical changes against different opponent strengths.
- Behavior during congested fixture schedules.
- Historical managerial matchups where sample sizes support inference.

Do not infer predictive head-to-head effects from isolated meetings.

### Matchup intelligence

- Player versus opposing team.
- Player role versus opponent positional weaknesses.
- Attacking unit versus defensive unit.
- Midfield and tactical matchups.
- Direct player-versus-player interactions when genuine event evidence exists.
- Expected starting lineup matchups.
- Historical head-to-head evidence with recency weighting and sample-size shrinkage.

### Match context

- Venue and home advantage.
- Rest days and fixture congestion.
- Domestic cup, European and international appearances.
- Travel and workload where verified.
- Injury and press-conference information.
- Weather and pitch conditions where supported by evidence.

Systematically assess legitimate data sources for availability, historical coverage, identity integrity, timestamps, licensing and accessibility.

Do not spend the entire execution budget on one inaccessible provider. Use legitimate alternatives and continue independent work.

## 3. Match-first predictive architecture

Develop and compare a hierarchical predictive approach:

1. Predict team-level attacking and defensive performance.
2. Predict match-level scoring and event distributions.
3. Predict likely starting lineups and player minutes.
4. Predict player-specific involvement in team events.
5. Predict individual football events.
6. Convert event distributions into season-correct FPL points.
7. Optimize the immediate gameweek squad and starting XI.

Compare this architecture against direct player-level prediction and Recent Five.

Do not assume the hierarchical approach is superior without evidence.

## 4. Position-specific predictive models

Build and evaluate separate models for goalkeepers, defenders, midfielders and forwards.

Goalkeepers:

- Saves.
- Shots faced.
- Goals conceded.
- Clean sheets.
- Penalty saves.
- Appearance and bonus points.

Defenders:

- Clean sheets.
- Goals and assists.
- Defensive contributions.
- Goals conceded deductions.
- Cards, minutes and bonus.

Midfielders:

- Goals and assists.
- Chance creation.
- Attacking involvement.
- Clean-sheet points.
- Defensive contributions.
- Minutes, cards and bonus.

Forwards:

- Goals and assists.
- Shot quality and volume.
- Big chances.
- Penalty involvement.
- Minutes, defensive contributions where applicable, cards and bonus.

Apply the exact season-specific FPL scoring rules.

## 5. Predictive modeling and research

Evaluate meaningful candidate models including:

- Recent Five and other simple baselines.
- Recency-weighted models.
- Ability/form shrinkage.
- Regularized regression.
- Poisson and other appropriate count models.
- Expected-minutes conditioning.
- Opponent-adjusted event models.
- LightGBM and CatBoost where appropriate.
- Hierarchical team/player models.
- Calibrated ensembles.
- Monte Carlo scoring distributions and match scenarios.

Perform chronological feature ablation and model comparisons.

Learn feature weights from evidence rather than arbitrary fixed weights.

Test whether additional intelligence improves:

- Expected FPL points.
- Starting probability.
- Expected minutes.
- 60+ minute probability.
- Goals and assists.
- Clean-sheet and save probabilities.
- Identification of high-scoring players.
- Captaincy selection.
- Realized legal squad points.

Reject unnecessary complexity that does not improve predictions or decisions.

## 6. Player forecast output

For every eligible player and every fixture in the immediate next gameweek, generate where supported:

- Expected FPL points.
- Starting probability.
- Expected minutes.
- Probability of 60+ minutes.
- Expected individual football events.
- Probability of scoring 0–2 points.
- Probability of scoring 5+, 7+, 10+ and 15+ points.
- Prediction uncertainty.
- Principal contributing factors.
- Missing-data and fallback indicators.

Reconcile all fixture-level forecasts for Double and Blank Gameweeks.

Do not fabricate unsupported event probabilities.

## 7. Next Gameweek Dream Team Challenge

Implement a dedicated immediate-gameweek predictive benchmark.

Generate and retain four distinct recommendation outputs:

A. Unrestricted Dream XI, with legal formation but no budget or club quota.

B. Standard £100m Dream Squad, with legal 15-player composition, club limits, starting XI, captain, vice-captain and bench.

C. Matched Recent Five baseline using identical constraints.

D. Best achievable recommendation for the user's actual squad, bank, free transfers and available chips.

Keep unrestricted and constrained benchmarks separate.

After official results are available, calculate corresponding hindsight-optimal teams using identical constraints.

Measure:

- Realized FPL points.
- Net points after applicable transfer hits.
- Dream Team player identification.
- Top-scoring player ranking accuracy.
- 7+, 10+ and 15+ player identification.
- Captaincy and vice-captaincy regret.
- Starting XI and bench regret.
- Percentage of hindsight-optimal points captured.
- Improvement over Recent Five.
- Calibration and prediction errors by position.

Use hindsight-optimal teams strictly as evaluation ceilings, never as forecast inputs.

## 8. Historical experimentation

Use available historical seasons to conduct substantial predictive research.

Prioritize chronological walk-forward testing of immediate-gameweek forecasts.

Distinguish:

- Exploratory historical reconstruction.
- Verified historical predeadline evidence.
- Untouched chronological holdouts.
- Independently sealed prospective forecasts.

Historical datasets may support exploratory model development even where original predeadline receipts are unavailable, provided their limitations are explicit and post-target information is excluded from model features.

Never fabricate or backdate source receipts.

Evaluate models on common eligible player universes, common market resources and identical scoring rules.

Report uncertainty, sample sizes and negative results.

Do not tune repeatedly against a holdout and continue describing it as independent.

## 9. Learning from each gameweek

Build a systematic predictive error analysis:

- Was the expected starting lineup wrong?
- Were expected minutes wrong?
- Was the team-level match prediction wrong?
- Was the individual player-event prediction wrong?
- Did the model miss a tactical or positional change?
- Did the model overestimate finishing or clean-sheet probability?
- Was captaincy or squad selection suboptimal?
- Was the outcome consistent with ordinary football variance?

Separate predictive error, data error, optimization error and irreducible uncertainty.

Use these findings to prioritize subsequent research.

## 10. Integration and safeguards

Reuse the existing operational recommendation engine.

The immediate next-gameweek expected net points objective is primary for this research phase.

Retain realistic ownership, transfer costs and FPL legality for actual squad recommendations. Preserve 3–5 fixture planning as a secondary decision consideration rather than allowing it to dominate immediate predictive research.

Keep Recent Five as operational champion until an eligible challenger satisfies existing independent promotion criteria.

Do not change the locked GW15 implementation, existing frozen forecasts, trial reservations or authorization requirements.

Do not generate or register unauthorized prospective trials.

Do not execute actual FPL transfers or activate chips.

## 11. Autonomous execution

This is a substantial development mandate, not a request to complete one experiment.

Recover unfinished work, verify remote HEAD and hosted checks, then proceed autonomously.

Run independent workstreams where useful:

- Football data acquisition and feature intelligence.
- Match and player predictive models.
- Immediate-gameweek Dream Team benchmarking and validation.

Use parallel agents selectively and conserve usage by sharing cached data and avoiding duplicated investigations.

Continue across all actionable research packages.

If a source is blocked, investigate alternatives and proceed with other independent work.

If an experiment fails, retain the result, learn from it and continue.

Use executable tests, reproducible experiments, saved artifacts and durable Git checkpoints.

Maintain the fixed 26-gate inventory and its four evidence dimensions.

Do not report speculative results as completed work.

Do not stop merely because a checkpoint has been reached or one package has finished.

Stop only when all actionable work is exhausted, an unavoidable owner-only dependency remains, future outcomes are the sole remaining dependency, or a genuine platform execution limit prevents continuation.

At the final checkpoint, report:

- Football intelligence acquired.
- Data coverage and missing sources.
- Models implemented and tested.
- Predictive improvements and negative results.
- Immediate-gameweek Dream Team benchmark results.
- Realized points improvement over Recent Five.
- Independent versus exploratory evidence.
- Remaining actionable research.
- Exact blockers and termination reason.

Begin immediately.