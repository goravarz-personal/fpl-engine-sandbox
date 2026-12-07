# Repository capability audit

Baseline `ccd6989`. Reviewed package entry points, season config, tests,
migration datasets and extracted field coverage, research reports and CSVs,
CI, and retained capture-to-settlement routes. Status describes evidence for
the named capability. Split statuses identify components at different
levels. Retrospective experiments reuse observed periods and have partial
publication provenance. No predictive capability is independently validated
or production ready.

| Workstream | Implemented evidence and classification | Gap and executable next work |
| --- | --- | --- |
| Historical FPL acquisition and provenance | **Software validated** receipt and deadline checks in `snapshots.py`, `official.py` and capture tests. **Retrospectively evaluated** four archive seasons. The independent result audit matched 380 kickoff times, with one disputed result. | **Not implemented** admission of independently timestamped historical universes. Define version and release-receipt matching, test rejected cases, and investigate distinct legitimate archives. |
| Manager identity, tenure and formations | **Software validated** normalized match context and publication gates in `providers.py`, `context_inputs.py`, `football.py`. Forty official match reports and two bounded observed manager changes. | **Partially implemented** tenure model. Official appointment records and formation continuity need coverage, and inferred changes require explicit uncertainty. |
| Manager versus manager | **Software validated** prior head-to-head counts and average points from admissible reports. | **Not implemented** tactical interaction or matchup support by formation. Add chronological interaction features with coverage indicators and test sparse samples. |
| Individual matchups | **Software validated** opponent club history and shared-fixture exposure primitive in `football.py`; the event path does not specify an opposing player. | **Not implemented** verified direct-duel features. Define explicit event links and provenance checks, reject co-appearance, and investigate event feeds separately. |
| Player roles, minutes, substitutions and rotation | **Retrospectively evaluated** minutes and appearance-conditioned prediction. **Software validated** prior start and substitute-minute feature extraction. | **Partially implemented** role and substitution distributions. Add explicit sample denominators, current-tenure windows and missing coverage. |
| Congestion, recovery, travel and international duty | **Software validated** official league rest and fixture density at deadline. Archive travel values cover 48 matches with unverified provenance. | **Not implemented** verified cross-competition and international workload. Model versioned workload and distinguish missing competition data from zero activity. |
| Stadiums and weather | **Software validated** Open-Meteo capture and issue-time parsing; current path accepts caller-provided coordinates and source. | **Not implemented** verified venue registry and historical weather join. Bind venue identity, coordinates, effective times, forecast issue and capture time. Probe alternative sources. |
| Penalties, set pieces and involvement | **Partially implemented** official role ranks, archive transition diagnostics and event counts. No stable ordered role feature in the live model. | **Not implemented** role-to-forecast join. Preserve unknown ranks, retain observed changes and evaluate conditional involvement. |
| Position-specific goal, assist, clean-sheet, save, bonus and defensive models | **Retrospectively evaluated** pooled, role and appearance-conditioned models in `position_research.py`. **Software validated** target-specific model interface, chronological export, and LightGBM/CatBoost adapters and tests. | **Partially implemented** full target coverage and calibrated live integration. Export paired event coverage per target, with optional scoring events treated as missing when unsupported. |
| Probabilistic points and correlated outcomes | **Software validated** seeded empirical player simulation and same-club rank scenarios. **Retrospectively evaluated** residual dependence. | **Partially implemented** joint match outcome model. Add proper distribution metrics and test calibration coverage; independent estimates require new eligible evidence. |
| Immediate and rolling match forecasts | **Retrospectively evaluated** Recent Five, role windows, 1–5 club matches and hold/hit policies. **Software validated** live forecast, freeze guards and rolling CLI paths. | Schedule-aware challenger remains unvalidated. Add decision-path observability and diagnose divergence without using future outcomes. |
| Transfers, captains, substitutions and chips | **Software validated** squad legality, prices, banking, hits, automatic substitutions, captain/vice and 2026/27 chips. **Retrospectively evaluated** transfers and captaincy; chip opportunity exercises are synthetic. | **Partially implemented** robust joint chip timing and rolling decision uncertainty. Keep annual rules and synthetic timing obligations separate from prospective acceptance. |
| Optimiser correctness and scalability | **Software validated** single-origin MILP and feasible beam sequences, with fixed-price horizon. | **Partially implemented** quality bounds and scalability. Remove equivalent solver calls, measure solve count, add bounded exact reference cases and report runtime. |
| Weekly review and prediction versus actual | **Software validated** guarded official capture, no-overwrite freeze, seal, shared-event scoring and monitoring. Existing freezes exercise actual ingestion. | **Partially implemented** production scheduling and evidence aggregation. Keep prospective settlement and promotion gated. Extend scoring component reports on test fixtures. |

The archive source and timing limitations are in [the source audit](sources/README.md).
Independent gates and comparative results are in [the validation report](VALIDATION_REPORT.md).

### Master charter operational checkpoint

The on-demand Recent Five entry point is software tested on a
675-player archived source and has completed a read-only public
refresh with the hypothetical example. Recommendation scenarios,
budget and current chip eligibility are available. Optional
free-only rolling state and immediate chip comparisons are
implemented and software exercised. These additions carry no new
historical outcome or independent prospective performance evidence.
Starts and minutes are descriptive, and advanced predictive
intelligence remains outside the operational champion. Practical
input, limitations and exact reproduction are in ops/ON_DEMAND.md.

## GW14 operational follow-up

- **Software validated** Private recommendation applies a receipt-gated
  availability mask before optimizing transfers and lineups. Uncertain
  availability is descriptive. Dates affect temporary ownership plans
  through per-round eligibility. Partial double forecasts approximate
  aggregate points by prorating for the eligible fixtures.
- **Exploratory** Checked single-fixture underlying event coverage and a
  goal-component replacement diagnostic. No held-out predictive or
  decision evidence. The underlying xG label is a provider estimate.
- **Partially implemented** Cross-competition workload gates and sparse
  minutes challengers. Verified cross-competition workload and short
  turnaround outcomes are still unavailable.

## Ability/form and fixture components

- **Retrospectively evaluated** Three pinned completed-match seasons
  compare Recent Five with longer, exponentially weighted and
  event-shrunk points forecasts. No independently verified deadline
  publications or continuous ownership score.
- **Software validated and exploratory** Five fixture-specific keeper
  components and rotation disagreement using retained official inputs.
  Future minutes and saves stay fixed per keeper. Rotation calibration
  and point gains require checked independent outcomes.

## Fixed-squad decisions and shots evidence

- **Retrospectively evaluated** Common 15-player hypothetical selection
  compares Recent Five and EWMA with actual mirror scoring, captain
  fallback and substitutions. It has no historical affordability or
  independent prediction evidence.
- **Retrospectively evaluated** Goalkeeper save rate with and without
  venue-specific opponent shot volumes. Team on-target counts are
  separate from direct player event links. Neither model is validated
  prospectively or supports a promotion.

## Minutes and outfield fixture components

- **Retrospectively evaluated** Earlier-round starts, appearance, 60+
  and minutes comparison and 17 common weekly squad selections.
  Role continuity derives from completed-match rows. No verified
  historical affordability, predeadline publication, manager, or workload.
- **Software validated and exploratory** Outfield per-fixture goals,
  assists proxy, clean sheets, defensive contributions and minutes.
  Capped aggregates preserve blanks, doubles and unknown components.
  No independently calibrated outfield probabilities or realized
  strategic decision improvement.

## Outfield decision scoring and usage attribution

- **Software validated and exploratory** Outfield fixture-to-score
  conversion distinguishes actual FPL assists and xA, checks full
  double coverage and cross-scores identical hypothetical resources.
  No independent calibration or realized transfer effects.
- **Retrospectively evaluated** Point attribution and choice changes
  across the prior 17 weekly usage-blend comparisons. No eligibility
  changes, refit or independent evidence.

## Forecast scale and checked settlement

- **Exploratory** Exact matched outfield component accounting and an
  observed-usage counterfactual diagnose projection compression.
  The common-tail decision study controls future forecast scope
  and leaves actual decision superiority unresolved.
- **Genuine prospective settlement** Three frozen hypothetical GW13
  plans were scored via checked official outcomes. The matched
  arms made identical decisions. Full player forecasts were not
  archived, so no high-return or population calibration claim.
- **Software validated** Common-cohort high-return scoring and
  receipt-dated public player state comparisons are available.
  Strict independent outfield player outcomes remain pending.

## Full forecast packet and high-return evidence

- **Software validated** Deterministic candidate and decision packet,
  digest and provider timestamp checks, and deliberately ineligible
  rehearsal mode. External authentic origin and provider round trip
  pending after existing reservations.
- **Exploratory** Underlying-event top player screen linked with
  forecast rank compression. No checked target, role change causality
  or improvement in actual captaincy, transfer or season points.

## Standing acceptance batch

- **Software validated** Explicit text transcriptions share the private
  champion's resource checks. No inferred purchase prices or chip use.
- **Software validated** Packet schema 2 records calendar and fixture
  slots for the entire research candidate universe. Checked fixture
  outcome joining and score attribution cover doubles, blanks and
  missing labels. Real provider proof and checked targets are pending.
- **Exploratory** Compare holding and refreshed replanning at the next
  archived deadline, with the same carried legal resources. A GW14
  projected difference does not establish realized transfer value.
- **Software validated** Research packet export reconciles native
  splits to round totals. Role-specific coverage on the two pinned
  archives remains incomplete and measures inputs, not accuracy.
