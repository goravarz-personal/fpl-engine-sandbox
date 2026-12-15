# Ordered roadmap
- [x] Import original ZIP, scripts and CSVs; inventory and reproduce legacy experiments.
- [x] Audit deadline timestamps, eligible universe, feature leakage and historical fixture availability.
  - Independently matched all 380 observed 2025/26 fixture identities and final kickoff times. Flagged one disputed migration score from final-label use; historical publication remains unverified. A fresh input-only official capture was retained and compared to the earlier calendar. A tested source-only scheduler discovers official next deadlines. Two retained GW13 receipts show late price, status and availability revisions. A tested release manifest loader can bind eligible historical inputs once independent receipts are available.
- [ ] Implement forward 3/5/6/8 GW forecasts and continuous transfer optimizer with bank, sale prices and hits.
  - Tested immediate predictions, one-to-five-club-game decisions, adaptive windows and hit buffers. Added same-state multi-deadline paid/free/hold counterfactual. Deduplicated equivalent capped beam solver calls. Verified schedules and prospective decision results remain open.
- [x] Implement autosubs, vice captain and dedicated captaincy.
  - Evaluation settles frozen picks using appearance labels. An opt-in captain-inclusive optimizer objective matches a reduced exact oracle. Historical scoring validation remains open.
- [ ] Implement wildcard, free hit, bench boost, triple captain, double/blank GW planning with season-specific rules.
  - Source-backed 2026/27 rules and chip-aware squad choices are implemented and sensitivity-tested. Executed immediate, deferred and no-chip synthetic scenarios for all four chips. Independent validation of chip timing remains open.
- [ ] Build historical manager identity/tenure, rotation, substitutions, manager matchups and formations.
  - Forty official matches of lineup, formation and substitution evidence retained with receipt times. Observed manager transitions are bounded by match evidence. Receipt-bounded formation interactions found no repeated manager pair. Appointment corrections and player-usage denominators are software tested. Exact appointment timing and historical coverage remain open.
- [ ] Model player matchups, rest, congestion and weather using verified as-of sources.
  - Official league rest, verified fixture-code joins and weather adapter are tested. Migration weather and travel coverage was inventoried with its publication limits. Normalized direct-event and workload receipts now distinguish explicit links and complete coverage. Venue-effective receipt linkage is tested. A post-hoc StatsBomb adapter audit verifies the direct-event link shape on one old sample. Real venue mappings, contemporary IDs and broad matchup coverage remain open.
- [ ] Test position-specific event models, Monte Carlo, LightGBM/CatBoost and ensemble calibration.
  - Chronological archives cover M1–M5, rest-only M9, M10, position-specific events and selection-weighted calibration. Simple lagged points led on net FPL points; matched decision attribution isolates roster and captain losses. Fixed role-window challengers and club residual dependence were assessed on observed periods. A separate post-GW15 role-window trial is predeclared and tested. Event export reports per-position label coverage, recovers explicit single-fixture totals including starts, and preserves ambiguous targets as missing. Chronological ablation models fit once per position and feature set. Marginal CRPS and joint energy scoring are software tested. Independent outcomes and calibrated joint scenarios remain open.
- [ ] Run full historical seasons and independent holdouts; compare actual user points where available.
  - Expanded to four retrospective seasons, with per-role and top-tail diagnostics. Recent-five remains champion, with prospective independent validation pending.
- [ ] Freeze predeadline predictions and integrate weekly reviews/audits.
  - GW13 and paired GW14 forecasts are archived. The guarded prospective GW15 protocol and opt-in settlement runner are ready. Paired settlement uses one checked event receipt for both policies. New frozen outputs can be verified and packaged for settlement by CLI. Weekly reporting includes gross, hit, captain and bench components. Batch settlement discovers all sealed single and paired archives, and paired reports distinguish decision differences from forecast calibration. Deployment and actual validation remain open.
- [ ] Publish reproducible report, limitations and live validation plan.
  - Interim report and runnable protocols are recorded in research/VALIDATION_REPORT.md. Final prospective evidence remains open.

The [capability audit](research/CAPABILITY_AUDIT.md) and
[dependency-aware backlog](research/task-queue.json) track implementation
and validation separately across all fourteen workstreams.

The [acquisition audit](DATA_ACQUISITION.md) separates proxy, access,
coverage, identity and publication failures. A one-venue archive join
is verified for feasibility. The [starts/minutes replay](research/STARTING_MINUTES.md)
improved retrospective start Brier but worsened minutes MAE and tied
an unconstrained points ranker. No feature or policy was promoted.

Conditional start/substitute minutes and lagged opponent strength now
have separate archive sensitivity results. Both full challengers
underperformed their relevant simple baselines on at least one key error
metric. No changes to the forecast champion or prospective protocols.

The observed venue registry maps 40 actual fixtures across 20 clubs,
with coordinates verified for Emirates only. The persistent runner
wrapper stages guarded forecasts and verifies sealed outputs on reuse.
An inactive GitHub Actions example and deployment limits are in ops.

Persistent deployment has a staged self-hosted workflow, local
write-lock test and explicit activation dependencies. Production
activation and hosted recovery tests remain open.

Separate predeclared usage and opponent event experiments have been
run. The observed 20-ground registry now has coordinates, with
assignments verified only for the 40 retained fixtures.

The two-receipt GW13 injury audit found no injured-to-available
transition. Dated return evidence remains an acquisition dependency.

Added predeclared incremental usage and midfielder decision results,
the integrated model comparison and 10 receipt-dated GW14 weather
inputs. Hosted-versus-persistent deployment is decided for design
purposes. Activation and independent evaluation remain open.

Hosted publication is staged with exact artifact timestamp binding,
append-only ref and a read-only acquisition/settlement cycle. Actual
service acceptance and activation require owner-approved configuration.

The fixed-formula continuous ownership scenario now carries states
across four comparable rounds and stops at missing realized labels.
Scheduled deployment, dated football context, chip policy validation
and independent results remain open.

Hosted activation now has a lower-cost daily cadence and explicit
owner checks. Continuous ownership attribution separates initial XI,
retained purchases, autosubs and captain points. Verified structural
blanks are tested separately from missing player outcomes, and checked
usage labels have a reusable receipt-gated reader.

The independently versioned stale-price calendar scenario settled all
ten predeclared 2024/25 rounds. Bench order, appearance-aware captaincy,
and equal-budget draft resilience have exploratory results. The strict
2022/23 run still stops at absent start labels. Official fixture-one
recovery mapped all 22 starters, opening a dated acquisition path.
Independent bench and captain decision validation remains open.

The 2022/23 lineup collector now reaches all 50 GW1–5 fixtures with
1,100 joined starting identities and observed manager and formation
context. Current receipts are suitable for archive recovery research.
Long-ownership replay still requires the whole window and a supported
transfer/deadline rule for the league-wide GW7 blank.

The predeclared 2022/23 recovered-start variant settled GW6 at 39
net per policy and preserved the GW7 stop. Official fixture assignments
establish the league-wide blank. Historical deadline and transfer
treatment remain necessary to simulate the continuous state past it.

Hosted CI failure was reproduced and fixed under the existing
unittest workflow. Both hosted runs passed for the correction.
Recovered and tested archived official GW7 deadline evidence and all
166 match lineups through GW18. A verified GW7 free-transfer transition
still gates the continuous replay. A binding synthetic bench-budget
experiment was completed. The separate midfielder ownership trial has
predeclared resources and chronology and leaves the frozen trials intact.

The midfielder challenger has a separate prospective protocol and a
completed preregistered grid. All original grid paths stop at historical
price coverage after one Gameweek. A separately preregistered two-round
verified-price sensitivity settles both deadlines. Historical fixture
availability, a longer supported continuous path, and independent
prospective outcomes remain open.

Early GW15 source-only weather coverage is 10/10 with tested fixture
identities, ground coordinates and receipt times. Shorter lead
capture and independent decision evaluation remain open.

Original GW15 execution now uses the pinned 661eaa9 source and
configuration. Offline protected-evidence acceptance passed.
Manual hosted acceptance still requires the owner's sandbox,
scoped publisher and explicit budget approval.

The separate midfielder trial now has tested admission, paired
projection and free-only state planning components. Its registration,
trusted opponent-rate evidence and independently sealed four-deadline
execution remain pending after the earlier reserved trials.

Offline hosted acceptance now verifies both GW15 UTC cutoffs and
independent-artifact recovery from retained evidence. The prospective
usage-blend feature path and separate template are staged for the
reserved post-role-window origin.

The future midfielder ownership block now has tested opponent source
gates, registration and independently anchored state continuity.
No future trial was registered or executed. The strict GW7 stop
remains without contemporary transfer-rule evidence.

Locked GW15 has a staged manual-only workflow, an archive-based
execution rehearsal and a tested artifact-independent backup path.
Owner authorization for workflow installation and dispatch, an
unchanged official origin, and owner-held backup storage remain
required before a prospective result can be claimed.

## Master charter and stable operation

CHARTER.md records the master objectives. Track A has a separate
private on-demand command and a full-pool archived demonstration.
Track B and Track C remain independent. Next add equivalent-condition
captaincy and appearance evaluation, then compare receding-horizon
transfer options and strategic chip opportunity cost without changing
the provisional champion or locked trials.

The on-demand decision audit now compares generated actions on one
common continuation and exposes an unpromoted cumulative selector
and shared-draw risk diagnostics. The baseline and default advice
remain immediate Recent Five. Next settle checked genuine forecasts
and predeclare a new outcome comparison after the reserved trials.
Appearance and downside calibration still need eligible outcomes.

Appearance research now has a checked-label distribution model and
chronological scorer. The two available input origins have no eligible
checked target outcomes. Next score them when finalized and test
selection and scoring separately on a fresh independent holdout.

### Opponent components and future appearance evaluation

- [x] Reproduce archived GW13/GW14 venue/club opponent scoring and structured lineup coverage with official receipt checks and target-result leakage tests.
- [ ] Independently evaluate opponent components against Recent Five at a fresh eligible origin. GW13/GW14 provide sensitivity and coverage only.
- [x] Draft the appearance evidence and settlement procedure after the existing reserved trial sequence.
- [ ] Register and capture that future appearance trial after the reservations. Require an eligible fresh origin and independent receipt before the deadline.
- [x] Bind retained converted penalty events to FPL player and fixture identities and report coverage against later official ranks.
- [ ] Evaluate complete penalty attempt and on-pitch denominators against prospectively retained set-piece ranks.
- [x] Cross-score same-resource GW14 decision policies and attribute projected XI, captain, vice, bench and banking differences.
- [x] Draft fixed opponent-component paired evaluation and promotion gate after reserved origins.
- [ ] Test opponent and venue exposure centering on independently eligible data. Current GW14 research is a projection sensitivity.
- [x] Join archived player appearances to verified opponent and venue exposure, and compare three research vectors and legal decisions.
- [ ] Isolate the exposure denominator with identical fit windows and compare at fresh eligible origins after existing reservations.
- [x] Isolate the exposure denominator on common verified player inputs and cross-score A/B/C and the original reference.
- [x] Audit consecutive same-manager lineup pairs and support for a short-rest rotation test.
- [ ] Acquire timestamped short-turnaround availability and all-competition workload for a fresh starts, minutes and bench evaluation.
- [x] Compare position, last-selection and recent-selection minute baselines and add a guarded workload challenger with sparse-data fallback.
- [ ] Validate workload on independent checked short-turnaround samples with trusted cross-competition player identity and minutes.

### GW14 operational follow-up

- [x] Enforce confirmed absences in private recommendation XI and captaincy. Keep dated returns distinct from saved ownership and regress blanks and doubles.
- [x] Measure checked xG/xA and scoring-event coverage and isolate a goal-component finishing sensitivity with verified lineup identities.
- [ ] Evaluate finishing, event calibration and decision value on independently eligible new origins. Compare ability/form shrinkage and fixture-specific clean-sheet/save probabilities.
- [x] Implement optional prior-receipt goals, xG windows and goalkeeper fixture-component diagnostics with legal cross-scoring.
- [ ] Validate underlying-event prediction and decision scoring after reserved trials on fresh independently sealed outcomes.
- [x] Reproduce a pinned three-season ability/form comparison and quantify high-return tradeoffs.
- [x] Emit interpretable five-fixture keeper components and quantify hypothetical rotation switches.
- [ ] Validate fixture-level probabilities and goalkeeper rotation on fresh checked outcomes, including verified shots faced where available.
- [x] Recover and validate EWMA versus Recent Five fixed-squad decisions, including captain, autosub and nonappearance attribution.
- [x] Join dated archived team shots and on-target counts to FPL keeper outcomes, and verify a separate direct shot-link case.
- [ ] Evaluate fixture-specific goalkeeper rotation and EWMA on independent sealed outcomes with complete same-resource ownership.
- [x] Compare position and longer-role minutes baselines on distinct early exploratory targets and settle common-squad decisions.
- [x] Extend verified fixture component previews to outfield players and test capped blanks, doubles and unknowns.
- [ ] Independently measure expected minutes and outfield components on sealed targets before testing rolling transfers or chips.
- [x] Score supported outfield fixtures without conflating xA with FPL assists, and cross-score fixed-path decisions and one-hit alternatives.
- [x] Attribute observed usage-blend decisions to XI, captain and autosub points without retuning the replay.
- [ ] Validate outfield score scale and decision value independently before using the model for carried ownership or chip timing.
- [x] Reconcile outfield forecast scale component by component and cross-score common continuation decisions.
- [x] Settle the frozen GW13 hypothetical decisions from checked official receipts.
- [x] Verify same-deadline changes in public availability, prices and roles without inferring historical onset.
- [ ] Evaluate 7+/10+, scale and realized decision value on independently sealed complete forecasts after reservations.
- [x] Rehearse deterministic full forecast packets and verify exact provider delivery and predeadline time gates offline.
- [x] Diagnose high-return forecast compression with verified underlying attacking and role fields without retuning.
- [ ] Independently seal a separately approved eligible forecast and score common checked 7+/10+ and realized decisions.
- [x] Validate private squad text transcription through the JSON advice pipeline.
- [x] Add checked fixture outcome joining and matched full-packet evaluation without a prospective dispatch.
- [x] Rehearse fixture slot coverage and compare fixed ownership against replanning from a later official deadline receipt.
- [ ] Independently evaluate carried ownership with matched sealed forecasts and checked outcomes across several deadlines.
- [x] Recover supported purchase bases from published deadline picks and dated public transfer and chip histories. Leave unresolved bases and current resources for owner confirmation.
- [x] Reconcile native fixture projections against round totals and preserve unknown Double Gameweek splits in research packets.
- [x] Quantify archived goalkeeper and outfield projection coverage against the full scheduled market and persist source digests.
- [x] Attribute archived fixture-model coverage gaps to usage, identity and scoring evidence, and decouple future goalkeeper coverage from immediate fixture evidence.
- [x] Use the same captain-aware immediate optimization objective for optional Wildcard and ordinary transfer alternatives on the full official pool.
- [x] Compare retained, excluded and unrestricted premium ownership on a matched archived market, including purchase basis, bank and later captain forecasts.
- [x] Separate absent usage labels from checked zero-minute history and audit league, position and verified team-position prior coverage.
- [ ] Independently evaluate the usage fallbacks on checked targets and quantify premium buy-back, future transfer and chip opportunity costs over several admissible deadlines.
- [x] Compare early and delayed Wildcard use across consecutive archived deadline markets with carried chip state and separately score checked GW13 captaincy and autosubs.
- [x] Test basis-aware premium reacquisition and net value of one follow-up transfer under captured market marks.
- [x] Retrospectively score league, position, team-position and recent usage priors on checked GW13, including players with zero recent usage.
- [x] Audit structured match squads for explicitly named unused players and distinguish omitted or unmapped players from positive affiliation evidence.
- [x] Reprice premium retain, sell and buy-back paths at an independently refreshed archived market and compare captaincy and transfer allowance.
- [x] Add opt-in joint later-captain optimization and compare it with fixed-ownership XI scoring under the pinned champion forecasts.
- [x] Apply optional matched captain objectives to the rolling ordinary transfer and chip opportunity paths, with season-rollout scoring regression.
- [x] Ablate older xG, older xA and recent workload effects on common-squad decisions and high-return identification across the pinned exploratory seasons.
- [x] Compare Wildcard-now, deferred dates and preserving the chip on separate carried ownership paths using a fixed projection scenario.
- [x] Audit the fixed narrow xG challenger against admitted official deadline sources and preserve champion fallback for missing older windows.
- [x] Prepare separately guarded twelve-round research input capture and verify historical club coverage for the narrow xG challenger.
- [x] Settle the frozen hypothetical GW14 decisions from checked official receipts and replay the unchanged usage models on the distinct GW14 target.
- [x] Add and rehearse the research-only twelve-round capture and strict historical club membership fallback, with the default and pinned GW15 capture paths preserved.
- [x] Evaluate fixed marginal player scoring probabilities on checked GW14 and report tail calibration and ranking separately from selection performance.
- [x] Reconcile narrowly scoped same-round kickoff revisions in the retrospective GW14 regret audit while retaining strict settlement defaults.
- [x] Audit verified upcoming-opponent home and away xG/xGA sample sizes and document remaining shot and tactical coverage gaps.
- [x] Recover and timestamp one additional checked round of official match sheets, with a digest-bound admission path that excludes later receipts from earlier origins.
- [x] Recover and verify public Premier League team shots, saves, xG and set-play metrics for 40 modern match identities with true receipt-time gating.
- [x] Extend exploratory historical keeper-shot joins to three additional pinned seasons with contradictory starts excluded.
- [x] Compare fixed minutes-conditioned score distributions and their realized two-market continuous ownership choices.
- [x] Attribute the checked GW14 15-point transfer gap and implement a local private squad audit with exact identity and resource checks.
- [x] Evaluate a fixed named-same-manager usage diagnostic separately from the recent usage baseline.
- [x] Run the predeclared exploratory team venue ablation for shots, xG and clean sheets without using later receipt times as historical availability.
- [x] Link full-match goalkeeper starts to verified opposing team shots over the twelve-round source window without claiming direct player shot links.
- [x] Recover and verify as-of manager inventory, fixed venue-save and outfield event research, two-market chip settlement and offline packet qualification.
- [x] Preserve separate implementation, verification, source readiness and independent empirical status on the 26 fixed baseline gates.
- [x] Audit historical manager formations, named substitutions and same-manager transitions from verified league match sheets.
- [x] Compare fixed club-score dependence Monte Carlo arms on common checked outcomes, with out-of-time calibration safeguards.
- [x] Implement offline qualified sealed origin cohort aggregation that leaves incomplete totals unknown.
- [x] Integrate strict cross-competition fixture and player identity receipt gates into positive workload features and validate the pinned international sample's readiness.
- [x] Export immediate research player-fixture distribution, minutes, event support and multi-window form from retained deadline archives.
- [x] Compare season-ordered learned form-window weights on common hypothetical XIs with no independent promotion claim.
- [x] Recover verified team-level tactical proxies and retain explicit missingness for sparse set-play and penalty fields.
- [x] Compare a fixed match-first goal allocation with direct player event rates and Recent Five on a common checked two-market replay.

- [x] Reproduce a matched unrestricted XI and legal £100m Dream Team
  replay with cohort-specific hindsight ceilings.
- [x] Measure chronological stability for verified team tactical
  channels before testing their incremental decision value.

- [x] Reconcile possession sources to checked official fixture identities
  and test as-of attacking-channel fit and fallback behavior.
- [x] Isolate player form, minutes and xG/xA signal families on a common
  earlier-season training and later-season scoring setup. Observed
  match archives support exploratory evidence only.
- [ ] Run a common-resource attacking-channel comparison on an eligible
  unreserved capture with demonstrably timely training-source receipts.

- [x] Compare direct, venue/opponent and match-first scoring on one
  verified goal-replacement cohort, including common-budget Dream
  Teams, cross-scoring and carried ownership across two checked markets.

- [x] Compare Recent Five and the retained official FPL `ep_next`
  field on common checked players, equal-budget Dream Team drafts
  and a matched carried starting state.
- [x] Decompose fixed older-ability and same-position peer priors
  into raw XI, autosub and captain points across four observed seasons.

- [x] Verify modern official commentary provision of named player
  shots, chance creation and positive shooter-to-goalkeeper links.
  Retain incomplete team totals and deadline readiness explicitly.

- [x] Compare the conditional repeatability of recent positive player
  shot shares against a positional prior on seven checked historical
  commentary batches, preserving missing and late evidence.

- [x] Compare fixed position-event forecasts and isolated additional
  opponent terms on the same supported players, legal draft rules
  and common carried starting state across two observed markets.

- [x] Compare fixed and earlier-season learned older-own captain
  rankings on the same Recent Five XIs and benchmark the official
  provider field on separately checked archived XIs.

- [x] Reconcile modern shots to checked team totals, named lineup
  exposure, substitutions and actual minutes, then compare common
  chronological role, individual and shrunk player shot rates.

- [x] Compare role-specific opponent shot-rate adjustments on the
  reconciled player exposure cohort using prior minutes and preserve
  the negative shots-on-target result.

- [x] Compare direct goal rates and two-stage observed on-target
  conversion across GW3–14 with conditional appearance scoring,
  negative MAE result and strict receipt eligibility reported.

- [x] Settle three- and five-club-match transfer alternatives on a
  common realized second deadline and compare with holding.
- [x] Compare older-own captain ranking after omitting the most
  nominated armband across observed seasons and earlier origins only.
- [x] Compare 2026/27 position scores using measured goals, minutes,
  nonappearances and checked clean-sheet components in named squads.

- [x] Score unconditional availability form and direct event scoring
  over checked market outcomes with explicit shot and eligibility
  fallback, separate Dream Team rules and carried decisions.
- [x] Audit GW15 publication without dispatch and test prior-only
  historical lineup and formation persistence.

- [x] Compare chronological aggregate MAE, aggregate squared and
  selection-weighted forecast objectives with checked common squads.
- [x] Attribute checked transfer mistakes, rank errors, high-return
  misses and legal same-resource hindsight regret.
- [x] Rehearse the next reserved origin's timing guard and verify
  the official calendar before owner-authorized execution.
