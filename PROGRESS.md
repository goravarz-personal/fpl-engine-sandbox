# Progress

Development branch: `dev/fpl-migration-audit`. GitHub `main` at `1d2a95f`
contains the three original parts. The prior migration tooling commit
`5a03c0f` is preserved. The checkpoint commit can be located with
`git log -1 --oneline -- PROGRESS.md`.

## Completed and verified

- Concatenated parts 00, 01 and 02. The 45,559,159-byte ZIP has SHA-256
  `47bdf58b35133217ebd8fd57445c023b7013c6cdb296c4fb3ad85bb516999614`.
  Both archives passed `unzip -t`. The extracted originals are kept under
  `artifacts/migration/legacy`. The [inventory](experiments/migration/inventory.json)
  records the original files and hashes.
- Ran the five legacy scripts in isolated output directories. The runner
  relocates `/mnt/data/` in staged copies and leaves originals intact.
  The four regenerated CSVs were byte-identical. Both optimizers also
  reproduced their archived results when fed the original predictions.
  See the [hash comparison](experiments/migration/comparison.json),
  [runtime versions](experiments/migration/runtime.json) and
  [metrics](experiments/migration/metrics.json).
- Audited 50 gameweeks and 500 Premier League fixtures across 2025/26 and
  2026/27. There were no duplicate per-week player IDs or league fixture IDs,
  missing league kickoffs, or league kickoffs ahead of their gameweek deadline
  in these exports. These tests check integrity of realized records. The
  [audit output](experiments/migration/deadline-audit.json) records the
  per-week evidence.

## Deadline findings

- The legacy model creates the prediction universe by joining target-week
  rows with previous-week rows. In 2025/26, the target-week identity/stat
  intersection added 89 candidates and removed 7 relative to the preceding
  week, summed over transitions. In 2026/27 it added 65 and removed zero.
  New candidates are excluded by the inner join even when they could have
  been available at the deadline. A target-week export is insufficient
  evidence of eligibility.
- The legacy fixture features use the target round's realized fixture
  grouping and home/away assignments. They have no versioned publication
  timestamps. The summary `snapshot_time` repeats across rounds and
  describes the summary file. It does not timestamp the separate fixture or
  player files. The archive cannot certify player availability, team, price,
  FPL projections, or fixture allocation at historical deadlines.
- Prior-GW outcomes feed rolling player and team features. The exported
  kickoff order is consistent with the windows in the legacy audit, but
  results, corrections and features still need availability timestamps
  before entering a point-in-time backtest.
- The workbook contains reported manager scores, proposed picks and a
  transfer ledger. The archive lacks authenticated team history and
  deadline captures to verify them independently.

## Partial next milestone

The point-in-time fixture-count baseline supports 3, 5, 6 and 8 gameweeks
with strict timestamp gating for data declared by the caller, a verified
schedule coverage requirement, and explicit unknown scores. It uses
historical mean points per fixture with an empirical position fallback.
It does not reconstruct provenance or ingest the legacy archive as a live
forecast input.

The rolling MILP selects today's transfers and models legal XIs over a
fixed post-transfer squad. It tracks integer prices, sale proceeds, bank,
purchase basis, hits and free transfers. It assumes current prices and a
fixed squad over each evaluation horizon, reoptimizing at the next deadline
when called with updated inputs. It needs complete prices for owned players.
It still needs an input adapter, full-season behavior, future transfer
planning and meaningful historical validation. Captaincy, autosubs, chips
and subsequent roadmap stages remain open.

## Resume here

1. Obtain source-verified predeadline snapshots of the eligible player list,
   clubs, positions, buy prices and availability, plus fixture schedules as
   published at each deadline. For each raw capture retain its UTC
   availability, provenance and digest. Obtain point-in-time prior results
   for training and separately source manager history if used for comparison.
   Keep the archived replay as a diagnostic.
2. Map those captures to `fpl_engine.forecast` and add tests that verify
   publication timestamps and full fixture coverage from the raw artifacts.
   Verify data availability before emitting historical forecasts.
3. Evaluate the baseline and rolling optimizer against simple policies on
   a verified chronological dataset. Extend the solver for future transfers,
   end-of-season horizons, and owned players missing from the buy pool.
   Then continue in roadmap order through scoring rules, feature modeling,
   independent holdouts and a production dry run that freezes forecasts
   before deadlines. Live validation requires subsequent match results.

Reproduction commands are in the [README](README.md). Forecast and solver
tests use synthetic cases. No independently validated historical
performance, untouched holdout, or prospective predictions exist yet.

## Candidate source for resuming

The workbook's PL Catalogue links are reachable as of this checkpoint.
The current `players.csv`, `fixtures.csv` and `gws/merged_gw.csv`
had no explicit capture timestamp columns. The read-only checkout at
`/workspace/scratch/fpl-catalogue-source` contains versioned 2026/27
exports and manifests. Commit `34243e11a6037bb8d4c84f52fdbc8995a8852d1e`
has a Git committer timestamp of 25 November 2026 at 09:10:48 UTC,
and its manifest lists 380 fixtures and completed data through GW11.
The manifest's export timestamp has no UTC offset and the commit is
unsigned. The GitHub commits API request was denied by the network
proxy. Resolve the source clock, upstream collection semantics and
version availability before adopting it. Treat older refresh coverage
and full-week eligibility as open checks.

## Multi-deadline planning checkpoint

The planner calls the timestamp-gated forecaster and uses the resulting
player snapshot as the complete buy universe. A target-week result cannot add
a player or affect a projected score. For each simulated deadline, the search
carries the previous squad, bank, paid prices, and free transfers forward.
It considers hold, free-only and paid alternatives and prunes with a
configurable beam. Market prices and eligibility are frozen at the planning
origin. The search does not certify global optimality or model future market
changes. The first move can be replanned with the next real capture.

`python -m unittest discover -s tests -v` passed 12 tests. On one
controlled schedule the planner waits, buys a defender in step two, then
rebuys the original defender in step three. The test exercises planning
windows of 1, 3, 5, 6 and 8 on identical inputs; no historical comparison
was run. Locate the implementation commit with
`git log -1 --oneline -- fpl_engine/planning.py`.

The Git push succeeded. GitHub API calls for draft PR creation and Actions
listing returned Forbidden. Repository PR and Actions pages returned HTTP
404 in the workspace. Hosted CI and draft PR creation remain unverified.

## Scoring and chip-state checkpoint

Added gameweek-wide scoring with ordered outfield autosubs, goalkeeper
replacement, formation limits, captain and vice fallback, hits, bench boost,
and triple captain. Dedicated captain selection maximizes expected captain
bonus from caller-supplied joint player scenarios. No production scenario
generator feeds it yet. Added configurable chip availability windows,
wildcard persistence, and Free Hit squad and bank restoration. Season-specific
rule sourcing, special transfer allowances, and choosing chips inside the
planner remain open.

The pinned virtual environment passed 18 tests, including double and blank
fixture counting, a legal autosub formation, the zero-point appearance rule,
captain scenario selection and chip persistence. These are controlled cases.
Production rule acceptance and historical evaluation remain pending. Find the
implementation commit with `git log -1 --oneline -- fpl_engine/scoring.py`.

Next exact task is to obtain a trustworthy first-availability record for the
PL Catalogue export commits (or another timestamped source), archive the raw
player/fixture captures with digests, and admit only verified snapshots to a
chronological horizon comparison. In parallel, extend chip policy using
official rules for each scored season and integrate selection into planning.

## Horizon comparison harness checkpoint

The chronological comparison uses one initial state and common deadlines,
rules and realized points for 1, 3, 5, 6 and 8 GW policies. It computes every
week's decisions from the eligible snapshot before accessing that week's
scoring labels. It commits only the first move in each proposed sequence
and replans at the next capture. It currently settles starting-XI points
minus hits only. Captaincy, autosubs and chips have standalone tests and
are pending integration into this comparison.

The pinned environment passed 19 tests. Controlled horizon inputs produced
22 net XI points for each horizon. An unselected player's counterfactual
target score did not change the choices or scores. No historical policies
were ranked. Find the implementation commit with
`git log -1 --oneline -- fpl_engine/evaluation.py`.

The [PL Catalogue candidate manifest](experiments/migration/pl-catalogue-candidate.json)
records hashes for the exact version of the source files. Its first verified
availability remains unknown. Next, corroborate publication with an
independent timestamp, acquire additional deadline coverage and verify the
input adapter against raw captures before running the historical harness.

GitHub's public page for the candidate PL Catalogue commit returned HTTP
200 and embedded the same committer date with `pushedDate: null`. The public
Actions page returned HTTP 200 but exposed no workflow run link to corroborate
the revision. Official FPL and Premier League rule-page requests returned a
proxy 403, so no season constants were inferred from those requests.

The current branch's local workflow equivalents passed in the pinned
environment. The reconstructed archive passed `unzip -t`, the regenerated
inventory and audit were byte-identical to the committed evidence, and
`pip check` passed. The hosted Actions API remains inaccessible from this
workspace. Publish the prepared draft PR through an authenticated GitHub
session when available, then inspect its hosted check results.

## Phase 2 branch and data admission

PR #1 merged at `d6b7513`. Its tree matched `47100ca` exactly. Work
continues on `dev/fpl-engine-phase2`.

The snapshot adapter checks normalized payload digests against external
evidence, requires a source and revision, enforces collection and first
availability strictly before the deadline, and rejects target-round labels
and fixtures outside the declared coverage. Caller-supplied attestations
still require independent trust review. The extant PL Catalogue evidence
does not establish that trust. The Vaastav archive serves historical
fixture and GW CSVs, but its README says the scraper runs after each GW.
The current export does not establish predeadline player eligibility,
prices or fixture versions. The Internet Archive CDX endpoint was denied
by the network proxy. No historical snapshots were admitted.

The forecast and planner now shorten the horizon at season end. The
22-test suite passed, including integrity and leakage rejection tests.
Implementation: `git log -1 --oneline -- fpl_engine/snapshots.py`.
Next: integrate substitutions and captaincy into evaluation without
using settled labels to choose the lineup.

## Evaluation scoring milestone

Horizon evaluation freezes the starting XI, bench ordering, captain and vice
using forecasts before reading realized labels. Finalized appearances enable
autosubs, vice fallback and net scored points. Points-only diagnostics remain
available. Captaincy predicts nonappearance from strictly prior observed
appearance labels and scheduled fixture count. The baseline approximates
appearance independence and assigns no learned fallback credit when labels
are unavailable. It requires calibration with verified historical data.

The 24-test suite passed. A controlled final-GW round covered every horizon,
replaced the absent starting goalkeeper, and awarded vice captaincy using
the frozen choices. A separate test rejected a deadline-time observation
from the captaincy estimate. Implementation: `git log -1 --oneline --
fpl_engine/captaincy.py`. Next: make rule settings explicit, optimize chip
choices and carry the chip ledger through evaluation.

## Chip planning checkpoint

The evaluation can compare available wildcard, Free Hit, Bench Boost and
Triple Captain options alongside normal transfers. Per-policy ledgers enforce
caller-supplied allowance windows. Wildcard plans retain ownership and Free
Hit plans restore permanent state. The policy chooses chips at the current
deadline using a fixed-squad estimate, then settles bonuses on finalized
appearances. Full-season chip timing, effective season rule configuration
from authoritative sources and joint lineup/chip optimisation remain open.

The 26-test suite passed, including all four chip alternatives, Free Hit
restoration and a controlled GW38 Bench Boost scoring 32 net points.
Implementation: `git log -1 --oneline -- fpl_engine/chips.py`. GitHub
denied the new draft PR API call and hosted Actions queries. The prepared
PR body is at `/workspace/scratch/fpl-engine-phase2-pr.md`.

## Football feature contracts

Added an as-of feature builder for manager announcements and tenure,
manager head-to-head results, last known formation, player starts and
substitution minutes, club and individual opponent exposure, player rest,
seven-day workloads, and archived weather forecasts. It filters late reports
and chooses the latest admissible version. Individual opponent exposure
counts shared fixtures from the supplied reports, without claiming direct
duels or overlapping minutes. Appointment, lineup and weather histories
still need verified population. The features are not yet fitted or scored.

The 27-test suite passed. The football test exercises exclusion of
deadline-time announcements, reports and weather, plus target-fixture
exclusion and a known 74-hour rest case. Implementation:
`git log -1 --oneline -- fpl_engine/football.py`.
Next: verify external appointment/report archives and immutable fixture
and price availability, then connect the tested feature contracts to
chronological model comparisons. Chip timing and full-season validation
remain open pending the earlier checkpoints.

## Empirical simulation checkpoint

Added seeded point and appearance resampling from admissible historical
fixture rows. It preserves point/appearance dependence within one draw and
aggregates doubles and blanks; player and fixture draws are independent.
Position-level sampling is an explicit fallback. This is a simulation
baseline, with no fitted event models, LightGBM or CatBoost comparisons.
The 28-test suite passed, including deterministic reruns and exclusion
of deadline-time result labels. Implementation:
`git log -1 --oneline -- fpl_engine/simulation.py`.

## Model and weekly artifact checkpoint

Position-specific estimation now gates training features and label
availability by deadline and compares a historical mean with histogram
gradient boosting, LightGBM and CatBoost. The optional estimator versions
are pinned in `requirements-models.txt`. Chronological ensemble calibration
uses previously frozen, settled predictions and nonnegative weights
summing to one. All four estimators executed on controlled data. This is
a smoke test, with no historical fit, measured superiority or feature
ablation result. The implementation commit is
`git log -1 --oneline -- fpl_engine/models.py`.

The weekly artifact interface writes recommendations without overwriting
prior records, refuses a late freeze, and verifies the independently held
digest before settling postdeadline scoring. Scheduling, authenticated
time/storage, automated ingestion and monitoring remain open.

The pinned environment with optional estimators passed 32 tests and
`pip check`. Run `python -m unittest discover -s tests -v` after installing
`requirements-models.txt` to exercise the complete suite.

### Resume from here

1. Independently timestamp historical source revisions for player eligibility,
   prices, fixture versions and prior outcome availability. Independently
   authenticate those records before building normalized captures. Keep
   incomplete weeks out of comparative results.
2. Source season-specific transfer and chip rules and wire them through the
   planner. Extend current-deadline chip selection to allocate inventory
   across the season. Add tests for eligibility gaps and season rule changes.
3. Populate manager/report and weather tables with publication evidence and
   connect those features to verified event targets. Calibrate and ablate on
   a chronological validation set, then freeze choices for an untouched
   holdout. Compare against simple policy baselines and authenticated actual
   manager history if available.
4. Schedule read-only ingestion and writing of recommendation artifacts to
   authenticated, independently timestamped storage. Run a prospective dry
   run and wait for subsequent finalized match results before live evaluation.
5. Submit the new draft PR from the pushed branch through an authenticated
   GitHub session and inspect hosted workflows. GitHub denied the PR and
   hosted CI API calls from this environment. PR #1 was left merged.

## Season chip allocation prototype

An assignment solver now allocates chip inventory across season weeks
given origin-forecast incremental values. It respects allowance windows,
prior usage and one chip per gameweek. The 33-test suite passed. In the
controlled overlapping-window case, the selected schedule had 25 units of
synthetic uplift versus 21 for the alternative peak-week allocation.
These are test values, with no historical points claim.

The allocator assumes independent week-and-chip uplift estimates. It does
not yet generate those estimates from authenticated season forecasts or
jointly update transfer and squad state across chip weeks. Next, connect
origin-forecast chip values to the allocator and evaluate the first
committed action against the no-chip baseline. Implementation:
`git log -1 --oneline -- fpl_engine/chips.py`.

## Deadline chip allocation and eligibility

PR #2 was created as a draft and the user confirmed hosted Actions passed
for `fe25736`. Work remains on `dev/fpl-engine-phase2`.

Evaluation now values future chip opportunities using the same origin
forecast and successive no-chip transfer states. The allocator can reserve
a chip for a later week and only executes the first action. Eight weeks is
the default lookahead. A full-season allocation requires explicit fixture
coverage and a longer origin forecast. Future chip gains are independent
proxies along the baseline trajectory; they do not model interactions
between future chip plays.

A source-labelled season profile configures transfer deductions, banking,
chip windows, saved transfers and Free Hit spacing. Evaluation validates
the season and final gameweek against the profile. Official FPL rule pages
returned proxy 403, so no unverified season profile is bundled. Added
coverage for overlapping windows, cross-window Free Hit gaps, season
mismatch, and deferring a chip without consuming inventory. The 36-test
suite passed with the optional estimators.

The GitHub Events API and GH Archive endpoint for the PL Catalogue
candidate were both denied by network policy. No historical snapshot was
admitted. The official live bootstrap endpoint and Open-Meteo historical
forecast documentation were also denied. Next: connect validated
football-feature records to controlled chronological feature ablation
and prepare opt-in ingestion against a configured authenticated source.

## Football modelling and prospective feed

Numeric football context now has a stable model input order, including
explicit unknowns. Chronological feature ablation uses one settled holdout
and admits only labels settled before the holdout began to training. The
controlled fixture has one scored row and MAE 2 for the full and ablated
mean model. This does not estimate historical feature value. The manager,
matchup and weather tables remain unpopulated pending verified source
records.

The prospective path makes three HTTPS GETs with a caller-supplied bearer
credential against a normalized, configured feed. Redirects are refused.
It records first receipt, plans from that snapshot and freezes incoming
and outgoing recommendations plus chip and lineup choices. The 39-test
suite passed, including a mocked feed-to-freeze test. The official live
endpoint is blocked and an authenticated normalized feed has not been
configured. No production feed, scheduler or prospective result is claimed.
Next: retain raw receipts and add audit monitoring over verified outcomes.

## Independent evidence and monitoring checkpoint

The migration ZIP contains 38 gameweek lineup, incident, fixture and player
match-stat CSVs of each kind for 2025/26. For 2026/27 it contains 38 fixture
and player match-stat CSVs, and no gameweek lineup or incident CSVs. These
are file counts, not verified coverage or publication dates. Neither
season has manager- or weather-named gameweek files. No retrospective
records were admitted as timed features.

Optional prospective capture storage now retains the three response
payloads and their first-receipt manifest. The weekly artifact binds
those digests, a model revision, the transfer and chip decision, and an
expected net score. Monitoring verifies each independently retained
recommendation digest, rejects duplicate gameweeks, excludes outcomes
unsettled at the cutoff, and reports cumulative net points, error and
coverage. In the controlled monitoring test, 24 actual points versus 21
projected produced MAE 3. No live result was observed. Forecast net
points currently approximate captain bonus from the starter estimate,
while settlement includes autosubs and vice fallback.

The 40-test suite passed with optional models installed. `pip check`
passed. New tests include chip window opening and expiry, same-week
exclusion, zero-hit requirements and the configured saved-transfer
reset. The hosted Actions API still returned Forbidden. The confirmed
hosted success applies to `fe25736`.

### Next exact tasks

1. Provide a trusted historical publication record for the PL Catalogue
   revision or another complete source. Independently authenticate
   coverage, season rules and publication metadata for fixture, price,
   manager and weather records before populating the model tables.
2. Configure a read-only HTTPS snapshot provider and a secret binding.
   Capture a real predeadline round, archive the payload and independently
   retain its digest, then audit only after results finalize. Deploy
   scheduled ingestion and monitoring only after this dry run succeeds.
3. Run full-sample and ablated models on common settled weeks, followed
   by an untouched holdout. Compare against simple squad policies and
   independently verified actual-manager history. No historical or
   prospective ranking is available yet.

## Operational command checkpoint

Added `python -m fpl_engine plan` for authenticated read-only planning
from a deadline config and `python -m fpl_engine report` for independent
label auditing. The reporting command verifies the outcome digest and
season/gameweek association before settling the frozen recommendation.
The subprocess tests cover a controlled 24-point result, 2-point absolute
error, altered labels, cross-week labels, and missing credentials. No actual
historical or prospective score is represented by those numbers.

PR #2's comments are currently inaccessible in the GitHub API (Forbidden)
and repository web page (404). Requested an authenticated read connection
or the comment text. A provider and independent settled labels remain
required for real prospective operation and validation.

Run `python -m unittest discover -s tests -v` in the pinned optional-model
environment. The 42-test suite passed.

## Public FPL API planning adapter

Supervisor instructions are taken from the remote branch's
`SUPERVISOR.md`. Fetched and integrated handoff `8f305e7` without force
pushing. The supervisor reported hosted checks passed for `fa794f6`.

The official adapter reads public bootstrap, fixtures and recent settled
event resources over HTTPS GET, without credentials. It verifies the
official deadline, complete home/away fixture pairing and gameweek
assignment before normalizing inputs. It retains raw response receipts
alongside normalized inputs. Player purchase eligibility is conservative
for unavailable and unknown status codes. Historical outcome features
are limited to earlier events marked finished and checked, and receipt
times only establish prospective availability.

The 45-test suite passed, including official payload fixtures, deadline
mismatch, unassigned fixture rejection, and ineligible purchase rejection.
The live bootstrap probe returned a proxy 403. To run prospectively,
allow `fantasy.premierleague.com` in the execution environment, retain
receipts independently and supply the verified deadline, season rule
profile and squad. No API credential is required for the public adapter.

## Official finalized outcomes

The `collect-outcomes` command reads the public event only after its
official deadline and after FPL marks the round finished and checked.
It binds positions to the retained predeadline snapshot, verifies all
recommended players are present, and records raw postdeadline responses
alongside normalized outcomes. A controlled test verifies that a red
card at zero minutes still counts as an appearance and that unfinalized
and altered inputs are refused. All 46 tests passed.

Next real run requires outbound HTTPS to `fantasy.premierleague.com`
or an approved external read-only provider, verified season rules and
a legal initial squad. After forecasting, independently retain the
recommendation digest and wait for the official event to finalize.

## Common-window hold baseline

The horizon evaluator can now include a hold-squad baseline with the
same deadline forecasts, lineup selection, autosubs and captaincy as
the active policies. It makes zero transfers and plays no chips. In the
controlled final-round fixture, it scores 24 points versus 32 with
Bench Boost. This validates the comparison path but supplies no evidence
about historical or prospective relative performance. All 46 tests and
`pip check` passed.

The supervisor file was fetched and reread at each checkpoint. The next
external prerequisite is network access to the public FPL API or a
verified approved feed. The next executable live check is to freeze one
genuinely predeadline recommendation with a verified season profile and
initial squad, retain the source receipts and digest independently,
collect the finalized outcomes, and compare against the hold baseline.

## First live predeadline freeze

The updated allowlist took effect in the current session. Official bootstrap,
fixtures, and GW8–GW12 live endpoint probes returned HTTP 200. The live
adapter read 675 player entries and a complete 380-fixture assigned schedule.
On 30 November 2026 at 16:55:57 UTC it froze a hypothetical GW13 squad ahead
of the verified 1 December 2026 18:30 UTC deadline. The squad spends £87.1m
against the official £100.0m budget and uses no chip or transfers. The
one-week policy projected 90.8 net points, which remain uncalibrated and
unverified against results. This trial has no linkage to a user account.

The [prospective artifact](experiments/prospective/2026-27-gw13/) preserves
both raw and normalized inputs, first-receipt metadata, the recommendation,
frozen model revision, and integrity digests. The bootstrap captured eight
official chip windows. A full season profile still needs verification of
chip interactions and transfer rules. Forty-eight local tests passed,
including the archive digest, deadline, squad position and budget checks.

After GW13 is officially finished and checked, extract the captures and run
`python -m fpl_engine collect-outcomes` against the frozen recommendation
and its evidence digest. Then record and audit the finalized labels without
changing the forecast. Additional independently scored trials and a
prestated benchmark comparison are required to validate predictive value.

## Opt-in official settlement

Implemented `settle-archive` with digest-bound inputs and outputs,
bounded retry/backoff for transient network failures, and repeatable reuse
of finalized receipts. An unfinalized round returns pending. The command
keeps the original forecast separate from settlement writes. A persistent
runner can use the example crontab after deployment review. The local
receipt clock must be corroborated by the runner or timestamped storage.

The official GW13 command returned pending. The 50-test suite passed,
including pending-to-settled transitions, retry, idempotency and altered
receipt rejection. No GW13 result was scored.

## Manual manager input, season profile and paired benchmarks

The planning CLI accepts explicit manual manager state, either inline or in
a local file. It requires purchase prices, bank, available free transfers
and chip usage and validates the ledger against the supplied season rules.
Private account data are neither fetched nor inferred.

The verified 2026/27 profile uses the chip windows and transfer cap in
official bootstrap config and the official Rules route's assets for the
four-point hit, retention of saved transfers and Free Hit spacing. The
config records the source URLs and SHA-256 values. Live planning rejects
a profile whose windows or cap diverge from the current official feed.

A hypothetical draft can now freeze projected-points and cheapest-legal
hold policies from the same captures. The hold policy never plays chips
or transfers. Budget and club restrictions apply to both drafts.
The 54-test suite passed. The original GW13 artifacts are unchanged.

## Paired GW14 freeze and chip-aware lineup optimization

Before either match round had settled, a separate hypothetical GW14
recommendation and cheapest-legal hold benchmark were frozen against one
official capture. Both cost under £100m. The projected policy spent
£81.4m, selected Triple Captain, and projected 101.0 net points. The
benchmark spent £61.6m and projected 6.25 with no transfers or chips.
These early, uncalibrated forecasts are pending outcomes. Their source
receipts and model revision are archived in
`experiments/prospective/2026-27-gw14`. The GW13 freeze is unchanged.

The current optimizer can now transfer for a scoring Bench Boost slot
and optimize the extra captain objective jointly with transfer and XI
selection. The Bench Boost tie-break prefers a higher-scoring starting
XI after fixing the full-squad objective and transfer count. The 55-test
suite passed, including the scoring-bench transfer case. The two freezes
retain their original model revisions and do not use later changes.

## Paired scoring, uncertainty and official fixture context

Paired settlement checks that the two policies bind identical captures
and compares points only when the finalized official event hashes match.
Both reports retain their separate digest-addressed receipts. GW14
returned pending. No outcome or points difference has been observed.

The archive simulation rechecks frozen hashes, uses a common seed and
applies autosubs, captaincy, chips and hits to each sampled lineup. For
the frozen GW14 policies, 1,000 draws with seed 42 gave a projected
10th–90th percentile range of 76–122 for the candidate and 7–14 for the
cheapest-legal hold. These are uncalibrated independent-player model
ranges. The benchmark is deliberately weak and the simulation does not
establish predictive advantage. The result is archived separately at
`experiments/diagnostics/gw14-empirical-simulation.json`.

The official adapter now retains fixture kickoff and completion flags
and observed per-fixture event values. League rest uses only confirmed
prior kickoffs, while scheduled congestion uses the captured calendar
and preserves missing values. Manager, weather and individual matchup
source provenance and fitted effects remain open. Fifty-eight tests
passed, including same-event paired scoring, confirmed rest, and
uncertainty settlement.

## Context admission and event-training join

The official capture-to-model join now binds an eventual fixture label to
one eligible player and scheduled fixture in the retained deadline
snapshot. It uses the position, home/away, verified league rest, scheduled
fourth-week-independent congestion window and admissible prior results
from that deadline. Labels must arrive after the deadline and kickoff.
Optional external manager, lineup and weather captures require digest-bound
publication evidence before their features can enter rows. Missing values
remain explicit. The tests confirm late-history exclusion, correct as-of
position, target binding and rejection of weather issued after its capture.

The Premier League match and club pages returned 200. The official GW12
lineups route recognized the match code but served a client-rendered
shell. Its configured structured-data host
`sdp-prem-prod.premier-league-prod.pulselive.com` and the Open-Meteo API host
`api.open-meteo.com` were blocked by the proxy. No manager, direct matchup
or weather records were admitted. Source hosts require approved egress or
independently verified captures. Historical same-deadline snapshot
coverage is still unverified and no historical ranking has been run.

The 60-test suite passed. The checkpoint includes an opt-in GW13 and
paired GW14 settlement schedule example. To repeat the full checks:

```sh
python -m unittest discover -s tests -v
python -m fpl_engine settle-archive experiments/prospective/2026-27-gw13 artifacts/settlements
python -m fpl_engine settle-archive experiments/prospective/2026-27-gw14 artifacts/settlements --paired
```

Next sequence: admit verified football context captures, extract settled
per-fixture labels for retained prospective snapshots, train only from
rows available before each prediction deadline, and compare model and
holdout results under matched policy evaluation. Enable scheduled
production settlement only after deployment review.

## Offline event export

The `export-event-rows` command verifies the forecast's full capture
chain, the completed settlement binding, official source URLs and
finalized receipts before exporting position-specific rows. It
reports exclusions for player–fixture combinations outside the
original deadline universe and rejects duplicates. A pending GW is
refused. Sixty-one tests passed, including a controlled event export.
No GW13 or GW14 labels have been exported as results.

## Chronological model evaluation entry point

The `evaluate-events` command takes separately retained export digests,
a named target and explicit holdout and audit cutoffs. It uses the same
holdout for all requested models and feature ablations, excludes labels
unavailable at the training cutoff, and rejects duplicate weeks and
mismatched feature schemas. It defaults to a position mean and histogram
gradient boosting and can select LightGBM and CatBoost when installed.
The 62-test suite passed. The only evaluation scores here are controlled
test values.

The frozen GW13 bytes still match `f1518bb`. Resume with
`python -m fpl_engine settle-archive experiments/prospective/2026-27-gw13 artifacts/settlements`
and the paired equivalent for GW14. Once the resulting artifacts are
independently retained, run `export-event-rows` for each and prepare a
manifest before invoking `evaluate-events`. Additional rounds or verified
historical captures are needed for robust holdouts. Structured Premier
League lineup and weather egress remain unavailable.

## Structured providers, forecast inflation and matched hold

The allowlist retry reached both providers. Premier League match 2645305
returned official FullTime match, lineups and events JSON. The intake
joins provider match, team and player codes to the retained FPL capture,
checks kickoff and score, and preserves two formations, manager IDs,
starters, substitutions, minutes and shared-opponent exposure. The first
real GW12 context capture is in `experiments/context/2026-27-gw12-ars-mci`.
Observed availability is the 30 November receipt and cannot establish
historical availability at earlier deadlines or an appointment date. The
Open-Meteo endpoint returned 200. Its adapter accepts a validated venue
source, joins the exact UTC kickoff hour, and records receipt time because
the response does not expose an issue time. No venue mapping was inferred.

The old GW14 forecast used four settled rounds. All four event payloads
included nonappearances, so the evidence points to selecting extreme
short-window means rather than dropping zero-minute rows. With the same
frozen XI, captain and chip, six position-mean pseudo-fixtures reduce the
GW13 projection from 90.8 to 50.19 and GW14 from 101.0 to 51.11. Replay
uses no outcomes, and the new live default is an explicit, uncalibrated
regularizer. No frozen bytes changed.

New matched-hold benchmarks share one exact initial squad, bank, free
transfers, chip inventory, allowance rules and capture. The benchmark
holds transfers at zero and may use the same scoring chips. Each artifact
binds the initial-state digest. The earlier budget-only GW14 comparison
is preserved as originally declared.

## Exploratory predictive and squad replay

The supervisor prioritized predictive research at remote commit
`1645549`. Reproduced the archived output hash comparison and metrics
byte for byte. Added a lagged-eligibility reconstruction and an automated
target-mutation leakage test. GW12 archive summary was not finalized, so
the planned holdout contains three scorable rounds (GW9–11). See the
research report and CSVs in `experiments/research/chronological-v1`.

The lagged-points policy had 168 net points and the validation-weighted
ensemble 156 on equal resources. The hold squad had 154. Ensemble player
RMSE improved from 2.153 to 2.025, without improving the net points goal.
The weight-3 shrinkage setting selected on validation reduced holdout
RMSE to 2.116 with worse MAE. No historical superiority or forecast
calibration is established. No changes were made to frozen forecasts.
The next test is a predeclared comparison of lagged points, weight-3
shrinkage and an event/minutes model on common, verified prospective
origins and an equal-state decision benchmark.

## Matched predictive benchmark and season rollout

The live paired freeze accepts `benchmark_policy: matched_lag`. This
benchmark uses an unshrunk recent-points forecast while sharing the
candidate's exact starting resources, capture, transfer horizon, optimizer
and chip rules. The existing matched-hold option instead tests the effect
of transferring. Both bind the same starting-state digest and the paired
audit requires that match. The older GW14 cheap benchmark remains
unchanged. The next prospective test is to predeclare prior 3 versus
matched lag on these terms, with a near-deadline capture and separately
retained digests.

The fixed-origin season preview carried squad, bank, free transfers and
chip use from GW14 through GW38. With the same initial £81.4m roster,
£18.6m bank and chip allowances, horizon 1 and weight 3 gave 1,522.39
projected points for the active policy and 1,501.25 for hold, with no
projected hits. These are model outputs under frozen prices, calendar
and rates, not measured performance or a claim of global optimality.
The reproducible diagnostic is in
`experiments/diagnostics/gw14-fixed-origin-season-preview.json`.

The 67-test suite passed. Verified per-match weather remains pending a
venue-coordinate source, and the first structured lineup receipt is
insufficient to fit or validate M6–M8. Actual advisory planning still
requires a manually supplied private squad state. Scheduled deployment
remains opt-in. No operational deployment change was made.

Next executable preview and prospective entry point:

```sh
python -m fpl_engine.season_preview experiments/prospective/2026-27-gw14 configs/official-2026-27.json --horizon 1 --prior 3
python -m fpl_engine plan deadline.json recommendation.json captures --benchmark benchmark.json
```

## Matched GW13 prospective trial and club context coverage

Created a separate GW13 matched-prior trial, retaining the original
hypothetical roster, bank and purchase prices with one free transfer.
The predeclared weight-3 challenger and unshrunk recent-points champion
shared one fresh capture, optimizer, one-week horizon and 2026/27 chip
allowances. Neither made a recommended transfer or chip play and both
chose the same lineup and captain. Their forecast estimates were 62.88
and 90.80 respectively. That will test forecast calibration in this
round, with no policy decision difference. Original GW13 and GW14
forecasts remain unchanged.

All ten GW12 structured match captures succeeded. The separate GW13
context diagnostic uses a later, still predeadline cutoff and covers all
20 clubs with last-observed manager and formation. Shared fixture exposure
is available in the receipts. Direct duels, manager tenure and causal
formation effects cannot be inferred. Context was not used in the
already-frozen matched trial. Wikidata, OpenStreetMap and Open-Meteo's
geocoding host returned proxy 403, leaving verified venue coordinates
pending. The forecast weather endpoint remains available.

## Expanded chronological challenger results

Completed the two-season batch in `experiments/research/challengers-v2`.
Recent-five scored 642 and 168 net points. Minutes adjustment scored 652
and 156, and event top-tail calibration scored 622 and 152. The one-match
window paid 348 and 56 points in hits. Free-capped horizons were close
to the champion; longer hit-aware flat-score extrapolation lost points.
The periods are retrospective, overlap earlier research, and do not
establish independent predictive superiority. Next: evaluate genuine
fixture-limited 3–5 game forecasts and short-horizon decisions separately.

## Next-gameweek and club-game accuracy

The fixture-count replay now scores the immediate GW separately from the
next three or five club matches. It distinguishes blanks and doubles,
and excludes changed teams, partial doubles and unavailable future labels.
In 2025/26, immediate RMSE moved from 2.078 for recent-five to 2.003 for
the per-match model. At three and five games, decay reduced RMSE from
4.288 to 4.092 and from 6.403 to 5.886, while worsening MAE. The short
2026/27 evaluation supports only 669 three-game rows and no five-game
rows. These results use retrospective fixture assignments and are not
time-verified predictions. See `experiments/research/rolling-v1`.

All 72 local tests passed. Official settlement commands for original
GW13, matched GW13 and paired GW14 returned pending. Development
continued through the transfer replay instead of waiting for them.

## Rolling decisions, captain objective and live availability

The matched-resource three- and five-club-game free-only variants
scored 674 and 689 versus 642 in 2025/26, and all three scored 168 in
2026/27. Allowing hits cut five-game net to 611 and 162. The samples
are retrospective, fixture assignments are unverified at deadlines,
and paired intervals do not establish superiority. Results and cases
are in the rolling-v1 report. Recent-five remains champion.

Joint captain objective did not improve free-only decisions. The
predeclared 25% minutes blend scored 670 and 160. Retain as a challenger
hypothesis only. Actual results are in the joint-captain report.

An opt-in immediate-GW availability cap reads the official
chance-of-playing field only for the explicitly next gameweek. It
scales down positive single-fixture forecasts only when the published
chance is lower than historical appearance frequency, and leaves
future weeks and doubles alone. A live GW13 probe adjusted 34 forecasts
and zero starters from the frozen matched trial. The source receipt and
diagnostic archive are separate from the frozen forecasts. Seventy-three
local tests passed.

The next verified data task is to settle frozen policies after official
checks, and to predeclare a free-only schedule-aware challenger versus
recent-five on a genuinely new prospective origin. Historical venue,
tenure, direct duel and forecast publication evidence remain unavailable.

## Prospective short-horizon challenger path

The live plan accepts `club_games: 3` or `5` and `free_only: true`.
The experiment keeps the immediate GW score intact, counts the entire
immediate double, skips blank weeks, and discounts later game forecasts
toward the position mean. The no-hit restriction follows each branch's
banked free transfers. Wildcard and Free Hit remain governed by their
own allowance rules.

For a future matched trial, use the same legal starting state and rules
for both policies, select `benchmark_policy: matched_lag` and set
`prior_fixtures: 0` for the candidate to isolate calendar truncation and
decay. Set a short transfer horizon, ordinarily five GWs, with the
fixture cap interpreted as club games rather than GWs. Keep the existing
GW13 and GW14 artifacts. In a smoke run using the original matched GW13
capture, both short-window versions proposed no immediate moves or
hits, with XI-only expected points of 81.4. This was a replay, not a
new freeze or scored outcome. All 75 tests passed.

Remaining research dependencies: GW13 and GW14 labels still need the
official checked state for prospective scoring; new near-deadline
captures are required for future independent trials; no verified
venue-coordinate source is available for weather; and timestamped
appointments and direct-duel labels across comparable historical
rounds are missing. Shared exposure and last-observed formations
cannot substitute for those sources. Historical publication timing
still prevents an independently verified backtest. Actual-manager
trials require a manually provided private starting state, so current
comparisons remain hypothetical.

## Immediate events and selected-tail audit

Appearance-conditioned points lowered aggregate MAE/RMSE in both
migration seasons. On actual 7+ scorers, however, it increased absolute
error in both periods. It returned weaker top captain candidates in
2026/27, so recent-five remains the decision baseline. Position results
for minutes and six event families, actual score bands, forecast-selected
calibration, and official set-piece/injury receipt coverage are in
`experiments/research/position-v1`. This is an observed-sample diagnosis,
not tuning or prospective superiority.

## Additional seasons and verified structured coverage

Added pinned 2023/24 and 2024/25 Vaastav sources as exploratory
retrospective comparisons. Using common label coverage, the two
Recent Five policies scored 720/349 with hits allowed and 737/369
when free-only. Shrinkage-3 free scored 737/372. Chips were excluded
for all models. The separate publication and cutoff limitations,
missing labels, season caps and source hashes are recorded in
`experiments/research/additional-v1`.

Thirty newly retained official GW9–11 receipts joined the ten GW12
captures. The new observational study covers 40 matches, 20 clubs
and 22 manager IDs, with two observed changes between match reports
and no repeated manager pairing. This supports subsequent prospective
feature capture and lineup/formation availability checks. It cannot
establish appointment dates, head-to-head effects, or direct player
duels. Missing weather venue coordinates were not inferred.

## Adaptive horizons and hit buffers

One-to-five-game, adaptive, and buffered-hit policies ran on the same
observed periods. Five-match free-only scored 689 and 168; adaptive
free scored 688 and 162. Five-match +2/+4 optimization buffers cut paid
hits, but neither improved on free-only. Realized deductions were still
four points. The diagnostics explain the MAE/RMSE trade-off: numerous
small-error regressions outweighed absolute-error gains, while fewer
large errors dominated the squared loss. Results and paired downside
statistics are in `experiments/research/rolling-v2`. Next, audit paid
moves against a same-state free-transfer counterfactual.

## Decision mechanism and fresh-capture protocol

The appearance-conditioned model's player-error advantage failed the
equal-resource decision replay. Free-only Recent Five scored 641/168,
the direct model 574/147, and the conditioned model 544/145. The change
in captain points explains only part of the loss. The combined
accuracy, high-score and decision evidence keeps Recent Five champion.
See `experiments/research/position-decisions-v1`.

The GW15 prospective protocol is fixed in `experiments/protocols/GW15.md`
before outcomes. It uses a six-hour near-deadline window, the official
next-event flag, free-only matched resources and frozen raw receipts.
No GW15 forecast was created outside the window. Official GW13 and GW14
settlement checks still returned pending.

Calendar audit found no changes between the two retained GW13 fixture
receipts. This checks two real versions, not historical absence of
rescheduling. The two migration seasons showed no FPL position-category
changes among 36,366 adjacent same-player comparisons. They did show
2,816 status and 269 observed set-piece-order changes. These archived
changes have no verified publication time or tactical role inference.
The official stadium page and club-profile asset expose the venue name
without coordinates. No timestamped historical weather or player
international duty feed was established.

## Same-state paid-transfer audit

Added immediate and fixed three-week paid-versus-free counterfactuals.
Standard paid five-match policy won once in seven same-week cases in
2025/26, but lost 62 points overall and won none over the following
three-week hold path. The +2 buffer won twice in seven three-week cases
but lost 33 overall. 2026/27 has no complete three-week paid pairs.
These are retrospective fixed hold paths rather than a causal claim or
a model of subsequent transfer opportunity cost. See
`experiments/research/hit-audit-v1`.

## Selection calibration, joint chips and serial risk

Validation-weighted top-tail calibration scored 559/156 versus Recent
Five's 641/168. Uniform role calibration scored 564/156. Neither
calibrator is promoted. The joint chip experiment scored 188 versus
177 for separate scoring chips and 168 without chips. The 11-point
difference is one Bench Boost with hypothetical inventory and no
future chip opportunity cost. Counts, captaincy and weekly results are in
`experiments/research/selection-v1` and `experiments/research/chip-v1`.
The serial-risk diagnostic leaves the five-game free challenger promising
but unproven (paired block interval −0.17 to +7.83 points per week).

Completed all independently defined fixed-input comparisons in this
batch. Next provenance/operation gates:

- The official checked states for GW13/GW14 are required to score their
  frozen recommendations. No predeadline forecast was overwritten.
- The guarded GW15 protocol becomes eligible inside its declared real
  six-hour window. Before that cutoff, an execution would fail closed.
- Historical availability, tenure, direct matchup, international travel
  and per-ground weather need independent timestamped sources and verified
  venue coordinates. Receipt-dated observations here are usable only
  prospectively. The official stadium asset has names but no coordinates.
- A manager-specific plan requires a verified private squad state. The
  independent comparison uses the predeclared hypothetical state and
  does not require or infer user data.

The latest full suite passed 86 tests. PR #2 remains draft and the
branch contains only read-only advisory planning and research.

## New batch A — Recent Five attribution

Ordered backlog: A diagnostic complete, B incremental form running,
C replanning counterfactual running, D chip scenarios running, E source
audit active, F prospective eligibility pending. The attribution assigns
73/15 lost points to the challenger roster path, 5/6 to XI, 19/2 to
captain and vice, and zero to bench priority or hits. It is a controlled
order-dependent diagnostic from the observed periods. Full player and
decision outputs are in `experiments/research/mechanism-v1`.

## New batch B — recency and club dependence

The fixed role-window challenger scored 659/178 versus Recent Five
641/168; EWMA scored 653/168. The minutes-regime blend and shallow
EWMA adjustment had mixed results. No retuning or prospective
promotion. Same-club centered residual covariance is positive in both
observed seasons and exceeds the within-role/week shuffled reference.
See `experiments/research/recency-v1`. It supports a future correlated
scenario candidate but does not calibrate joint outcomes.

## New batch D/E — chip opportunity and observed tenure

Executed 36 matched chip scenarios for all four chips, immediate
versus deferred versus no chip. Triple Captain averaged 102 deferred
versus 100.33 now; Bench Boost averaged 109.33 now versus 106.67
deferred. These are synthetic assumptions and do not supply predictive
evidence. See `experiments/research/chip-opportunity-v1`.

The retained official context supports two observed club manager changes.
For club 8 the outgoing manager was last observed 8 November and the
incoming was first observed 21 November. For club 16 the bounds are
8 November and 22 November. This is match observation, with exact
appointment dates, continuity and causal tactics unknown. The output
uses the existing forty official receipt-backed match records. The
Premier League search route returned 404 and Wikidata/Open-Meteo
geocoding remained blocked by 403. No weather venue, international duty,
historical timing or direct player duel was inferred.

Batch C remains active. F settlement and guarded GW15 eligibility
remain pending the official calendar. Existing forecasts are untouched.

## New batch C/F — transfer counterfactual and prospective checkpoint

Implemented a common-state paid/free/hold replay with the same free-only
optimizer at every subsequent deadline and an empty chip inventory. The
synthetic regression passes. Historical fixture assignment is a shared
retrospective scenario with unverified as-of versions. The planning
horizons are club games and the settlement windows are complete FPL
Gameweeks. See `experiments/research/replan-v1/REPORT.md` for the command.

Official settlement returned pending for the original GW13, matched GW13
and paired GW14 archives. A byte comparison to `d10a02a` passed for the
prospective archives and protocol directory. GW15 can only be captured
from 1 p.m. IST on December 12 if the official event and deadline still
match the predeclared protocol.

Weather follow-up reached the official Arsenal stadium page (HTTP 200).
The historical weather and historical forecast Open-Meteo subdomains
both returned proxy CONNECT 403. No coordinate or forecast-issued
weather observation was accepted. An independently timestamped historical
gameweek universe and schedule, independently sourced injury/role,
international duty, direct duel and venue/weather data remain missing.

The 2026/27 replay completed from checkpoint `eb0b849`: one matched
paid origin (GW10), 76 paid/80 free/66 hold immediately, then 110/110/96
over the available two Gameweeks. The three- and five-club-game
configuration produced identical decisions at that origin. Three- and
five-Gameweek evaluation windows are unavailable for this season.
All 92 local tests passed and `pip check` reported no broken requirements.
The exact next replay step is to collect and check the 2025/26 output or
run the same command with `--season 2025-2026` and an empty output path.

### Batch status after the 2025/26 replay and club sensitivity

The complete replay finished. With five-game planning, paid versus free
averaged −18.33 immediate (n=9), −23.38 after three weeks (n=8), and
−20.67 after five weeks (n=6). The GW30 origin was +2 versus free
after five weeks and −3 versus hold. The windows overlap, the calendar
is retrospective and no hit threshold has been promoted.

The opt-in club-rank sensitivity uses archived receipt-bound scenarios.
Under full rank dependence, the matched GW13 p10–p90 widened from
71–111 to 65–118. Identical archived decisions gave identical return
draws. Simulation is uncalibrated and is separate from settlement.
The full suite passed 93 local tests and `pip check` passed.

- A complete for the observed periods. Repeat attribution on new observed
  or independent results only after verified settlement.
- B fixed recency candidates and dependence sensitivity complete. Future
  candidate calibration needs an untouched eligible origin, including
  independent minutes and events evidence for any feature claims.
- C complete for the fixed retrospective sample. Verified replay requires
  predeadline versioned universes/fixtures. Do not turn the results into
  a prospective rule without that evidence or matched prospective data.
- D synthetic timing mechanisms complete. Replace hypothetical schedules
  and availability with archived as-of scenarios before ranking live chips.
- E official match evidence and follow-up source checks complete for this
  batch. Exact manager appointment, injury, direct duel, player travel and
  venue/weather sources remain unresolved.
- F official settlement pending. Retry `python -m fpl_engine settle-archive
  experiments/prospective/2026-27-gw14 artifacts/settlements --paired`
  and the two GW13 equivalents after results are checked. Run the existing
  GW15 command in `experiments/protocols/GW15.md` only when its guard admits
  capture. Broader independent and production acceptance remain open.

## Persistent autonomous research

Read supervisor successor `80549d4` and added the separate post-GW15
role-window trial specified in that review. It shares captured outcomes,
starting squad, official season rules and a free-only immediate
optimizer with Recent Five. The all-position Recent Five benchmark and
the fixed role windows differ only in the length of the observed
Gameweek scoring window. This remains a predeclared trial, with no
new forecast or prospective result. See `research/role-window-trial.md`,
`AUTONOMOUS_RUNBOOK.md` and `research/task-queue.json`. Next investigate
distinct historical archive and context sources.

Checkpoint `5609eb1` passed 95 tests and dependency checks. The
follow-on source audit cross-checked 380/380 final fixture identities and
kickoff times and uncovered one disputed migration score, 0–1 versus a
1–2 corroboration in both external sources. Prior availability remains
unverified. The paired settlement path now reports common-player MAE,
RMSE, signed error and coverage by position and for realized 7+ scorers.
No prospective trial metrics exist yet. All three official archive
settlement calls returned pending again. Reproduction and source blockers
are in `research/sources/README.md`; the queue identifies the exact
remaining acceptance tests.

Checkpoint `d752c71` passed 97 local tests and reproduced the independent
fixture comparison exactly. The follow-on migration field inventory
covered all 380 league matches with lineup/incident rows, but only 48
with numeric weather and travel fields and 36 with weather descriptions.
No receipt or forecast issue timestamp was identified. The audit
retains coverage and rejects use as verified as-of inputs.

## Matched prospective settlement receipt

Starting from `24b7261`, fixed paired settlement so both frozen squads
are scored from the same checked official event receipt. Previously
each policy called the public API separately, leaving a valid pair
unreportable if finalized response bytes differed between calls.
The second policy now verifies and reuses the first policy's event
receipt, deriving its own labels from the shared deadline player
universe. Receipt integrity checks and the failure for mismatched
existing caches remain in place. An end-to-end mocked HTTP test settles
different archived GW14 squads with one event fetch and verifies cached
reruns. All three real archives returned pending on December 1 IST.

Checkpoint `3eccfef` passed 99 tests and `pip check`. The interim
[validation report](research/VALIDATION_REPORT.md) now consolidates
observed immediate decisions, rolling decisions, paid counterfactuals
and the prospectively predeclared acceptance criteria. Its linked
artifacts were checked. In the queue R03/R04/R07 require eligible
prospective events and checked settlement. R05 requires trustworthy
historical publication evidence. R06 requires timestamped football
context and venue joins. Final independent acceptance remains open.

## Archived trial handoff

From `d8305be`, added `seal-archive` to bridge the guarded plan command
and shared-receipt settlement. It verifies independently retained
recommendation digests, initial-state binding for matched pairs,
predeadline freeze, and normalized/raw capture digests before publishing
a fresh destination. Tested it offline with the existing matched GW13
archive. Both frozen recommendation files were reproduced byte-for-byte.
A tampered history receipt failed and left no new output. This is a
packaging check only. Results, release provenance and context source
dependencies retain their existing statuses.

## Capability audit and execution reset

Audited the implementation at `ccd6989` across all fourteen requested
workstreams. Independent predictive validation remains required for
production acceptance and challenger promotion. The new queue exposes
engineering, source research and software validation while prospective and
historical evidence gates stay intact. Next task E01 is deduplication of
identical beam optimizer calls after applying transfer caps.

Checkpoint `2881f47` passed 100 tests and dependency checks. E01 removes
duplicate optimizer calls after transfer limits are applied, keeping the
original first-seen order for tied choices. The one-week capped fixture
now calls the solver once (three equivalent raw options previously) and
returns exactly the direct solver decision. The existing multiweek
transfer regression covers horizons 1, 3, 5, 6 and 8. Next is E02,
formation interactions and observation coverage.

Checkpoint `20c5047` passed 101 tests and dependency checks. E02 adds
two-sided formation interactions and a latest-known report version gate.
Unpaired or mismatched context remains missing. The retained official
GW9–12 context yielded 80 ordered manager pairs with 80 paired formation
observations and zero repeat observations within a pair. This supports
software and coverage validation only. No causal effects or predictive
features were inferred from a single observation per pair. Reproduce:

```sh
python -m fpl_engine.tactical_interactions experiments/context/gw9-gw11 experiments/context/gw12-batch --as-of 2026-12-01T15:00:00+00:00
```

Next is E03, an independently trusted release manifest binding historical
player, fixture and prior-result bytes to one origin.

Checkpoint `f0ccc75` passed 102 tests and dependency checks. E03 adds an
atomic historical-origin manifest loader with independent receipt,
revision, deadline and all three payload bindings. The synthetic test
rejects a wrong revision, wrong origin, changed fixture bytes and
deadline-time availability. Real historical admission remains open.
Queue dependencies now link historical and operational acceptance to
their concrete engineering and acquisition prerequisites. Next is E04,
appointment correction ordering.

Checkpoint `1193fe0` passed 103 tests and dependency checks. E04 and E06
add tested football-context primitives. Appointment corrections resolve
by publication before effective-date filtering, including withdrawals
and delayed effective dates. Usage reports distinguish starts among
observed appearances and report the achieved appearance and substitution
coverage. Full squad eligibility is still unknown for incomplete
lineups. These primitives do not alter the stable live model feature
vector. Tests were synthetic. Next is E05, explicit direct-event links.

Checkpoint `6e0ac0f` passed 105 tests and dependency checks. E05/E07 add
a timestamp-gated normalized receipt for explicitly linked opposing
player events and covered competition workload. The synthetic coverage
test distinguishes zero minutes in a fully covered interval from
unknown minutes and rejects events outside coverage. Coappearance
cannot supply the explicit opposing event IDs. No real direct-duel
or international player workload records have been admitted. Next is
E08, verified venue and weather linkage.

Checkpoint `65c8f3d` passed 107 tests and dependency checks. E08 links
weather coordinates to a trusted fixture/venue receipt with an effective
interval and rejects ambiguous joins. E09 joins predeadline FPL
set-piece ranks to the frozen universe and preserves missing ranks.
GW13/GW14 retained receipts were roughly nine minutes apart. Among 675
same-club players, 66 penalty, 72 direct free-kick and 92 corner/indirect
free-kick ranks were paired, with zero changes in each group. That
interval does not establish longer-term role stability. E10 reports
scoring-target coverage per position and distinguishes explicit zero
from an absent label. The diagnostic uses earlier fixtures from the
GW14 receipt, without GW14 results. Next is E11, distribution scoring.

Checkpoint `b300b1b` passed 110 tests and dependency checks. Its GW14
legacy normalized history receipt contains 2,691 fixture observations
and no event breakdown fields. Missing counts in that diagnostic refer
to the normalized history. Raw event explanations are distinct and
contain scoring entries for a subset of observations.

E11 adds paired empirical CRPS and joint energy score. A two-player
oracle with equal marginals gives both models mean CRPS 0.5 and
different joint energy scores. E12 exhaustively enumerates lineups and
both affordable squads over a two-week fixture and finds 37 points,
matching the beam. This restricted free-only optimum does not imply a
global bound for full FPL. E13 adds gross points, hits, captain bonus,
autosub effects and Bench Boost contribution to weekly and matched
settlement reports. The archived GW14 synthetic settlement attributes
the two-point delta to Triple Captain. Next is E14 source acquisition.

Checkpoint `2c171ec` passed 112 tests and dependency checks. E14
executed 11 fresh source probes. Independent archive visit access
returned CONNECT 403. The StatsBomb event schema and one old match
file were accessible. The runnable source-format audit found 26 valid
reciprocal player links in 3,732 events. Current FPL IDs and historical
public availability remain unverified, so these events are exploratory
and not admitted for historical forecasting. The queue preserves all
acceptance blockers and engineering evidence separately.

Checkpoint `b9a1ce4` passed 113 tests and dependency checks. A fresh
inspection found that official fixture explanations omit some explicitly
reported totals even for single-fixture players. E15 now recovers totals
when the retained schedule shows exactly one club fixture and the
official event has one matching explanation. A conflicting total fails.
Double-Gameweek gaps remain unknown. The retained GW9–12 audit matched
2,691 observations and recovered 2,545 defensive contribution and 2,647
save labels, among other fields, from explicit totals. GW14 outcomes were
not used. Reproduce with `PYTHONPATH=. python research/tools/audit_event_recovery.py`.

Checkpoint `58e54b4` passed 114 tests and dependency checks. E16
batches chronological ablation fitting by position and feature set.
Training remains locked to labels available before the holdout begins.
A three-row, two-feature-set regression now uses two prediction batches
rather than six and returns the same MAE of 4/3, ignoring an explicit
missing training target. The optional LightGBM and CatBoost checks pass.
Next E17 is opt-in captain-aware squad planning with exact reduced
verification and no change to the existing prospective protocols.

Checkpoint `75b2a70` passed 115 tests and dependency checks. E17
adds opt-in highest-expected-starter captain points to the beam and
single-deadline solver. Its reduced two-week oracle returns 54, matching
the planner. Regular and Triple Captain copies are counted explicitly,
with existing defaults untouched. On one archived GW13-input replay,
both modes held the same hypothetical squad over three weeks. The
projected 9.4 points per week came entirely from including the captain
in the objective, with no demonstrated decision improvement. Reproduce
with `PYTHONPATH=. python research/tools/audit_captain_objective.py`.
Next is E18, no-forecast capture of additional first-party inputs.

Checkpoint `77ea8d0` passed 116 tests and dependency checks. E18 adds an
atomic input-only official capture, a digest-verified reader, and an
actual new GW13 bundle received before the deadline. It contains 10
receipts, 675 players and 380 scheduled fixtures. Match assignment
and kickoff times were unchanged from the prior day's receipt.
No forecast or result was produced. The receipt is in
`research/sources/official`, outside the frozen trial directories.

The expanded engineering/source batch E01–E18 is complete at its
specified software, coverage or exploratory evidence level. The
capability audit still lists production gaps including real feature
source acquisition, calibration, and prospective operations. Next
external triggers are verified as-of publications for R05/R06 and
official checked outcomes or eligible guarded trial windows for
R03/R04/R07. Use the runbook's recursive dependency review at the next
checkpoint. Recent Five remains provisional.

## Source-only scheduling

E19 adds official next-event discovery and idempotent acquisition within
a configurable window, independently of forecasting or settlement.
The live smoke check returned `outside_window` for a one-hour window and
`already_captured` for a six-hour window against the retained GW13
bundle. No second GW13 capture was created. A published deadline change
uses a separate path and the official capture rechecks event identity
before collecting bytes. See `ops/input-capture.cron.example` for a
persistent runner example. Deployment, independent archival attestations
and prospective acceptance remain open.

Checkpoint `3aad940` passed 118 tests and dependency checks. E20 compares
the two genuine GW13 predeadline bootstrap receipts. The same 675 players
were present. Twelve prices, eight status values and nine availability
values changed. Team, position and set-piece ranks were stable in this
interval. Counts can overlap by player. The later metadata is unsuitable
as input to the earlier frozen forecast. Reproduce with
`PYTHONPATH=. python research/tools/audit_player_revisions.py`.

## Weekly settlement discovery

From `d90e5a6`, E21 replaced hard-coded cron targets with sealed archive
discovery, including the previously omitted matched GW13 archive. A
malformed archive is reported without suppressing other outcomes, and
the CLI signals errors through its exit status. A live read-only smoke
run discovered all three forecasts and reported three pending, zero
errors. No forecast or protocol was modified.

## Starting labels and paired decisions

Resumed at `16f0770`. E22 adds official start labels to the event training
export. Auditing GW9–12 receipts recovered 2,691 explicit labels from
single-fixture totals. Double-Gameweek totals remain unallocated, and a
reported nonstart is distinct from missing data. Reproduce with
`PYTHONPATH=. python research/tools/audit_event_recovery.py`.

E23 records frozen decision differences and shared-state status
separately from points and player errors. The prior-three GW13 pair
is identical on all audited decisions and binds the same initial
state. Real batch settlement reports three pending, zero errors.
No prospective outcomes were used. Remaining triggers are checked
GW13/GW14 outcomes, the guarded GW15 and post-GW15 windows, and
independently timestamped historical and context receipts.

## December 2 acquisition and starting labels

From 9db72b6, E24 checked eight alternatives and consolidated blocker
categories in DATA_ACQUISITION.md. The StatsBomb 2015/16 payload has
both manager lists in 380 matches. Emirates match 111 linked to
Wikidata Q163995 and yielded 24 archived hourly weather rows.
The archive response did not expose its forecast issue timestamp.
No weather feature, historical origin or modern duel was admitted.
Proxy allowlist priorities are recorded separately from provenance
and provider requirements.

E25 ran expanding GW11–12 starts/minutes comparisons on 2,691 official
labels. Relative to trailing three, regularization improved Brier
(.1243 to .0995 and .1114 to .0884), worsened minutes MAE, and tied the
27/52 unconstrained points ranker. These periods were already observed
and receipt availability at earlier origins is unverified. Manager,
verified substitution/rotation effects and cross-competition congestion
remain dependent on eligible sources or future origins. Reproduction
commands and evidence are in research/STARTING_MINUTES.md.

Archive follow-up after d0305a3 separated changed connectivity from
content coverage. Software Heritage origin visits now return 404.
Common Crawl's index list returned 200 but both target queries timed
out. Wayback CDX returned 503 and archive.org's alternate availability
endpoint still returned CONNECT 403. No historical origin was admitted.
The updated audit limits proposed allowlist changes to still-blocked
relevant hosts. Retry release evidence only when the service responds,
or use independently dated exact publisher releases.

## Conditional minutes and opponent sensitivity

E26 adds a coherent empirical distribution and evaluates five origins on
the separate 2024/25 archive. Pooled conditional minutes MAE was 21.21
versus 12.79/13.47 for trailing-three/five. Constrained paired weekly
resets produced 198 points versus Recent Five's 235 and regularized
244. No challenger was promoted.

E27 tests a fixed shrinkage sequence on 2,254 fixture-player rows from
2023/24. Prior player-opponent samples met the two-match minimum on 14
rows. The full adjustment raised MAE from .904 to 1.021. The archive
calendar and outcome-publication proxies prevent independent claims.
See the research reports for reproduction and the guardrails.

## Observed grounds and runner deployment preparation

From 21b9056, E28 binds 40 official match ground records across 20 clubs
to the retained receipt hashes. Ten Wikidata searches produced candidate
IDs, then ten returned provider HTTP 429. Stopped acquisition without
retrying around the limit. Emirates is the only verified coordinate
record. No effective periods or alternate assignments were invented.

E29 adds a persistent runner wrapper for official guarded plan/seal
with config and dependency digests, immutable publication and validated
reuse. The archive-based regression verified single execution and
refusal of changed settings. A real outside-window GW15 dry run
returned the existing guard error and left no archive. Read-only
GitHub Actions and persistent runner examples are staged outside
activation paths. No external runner was installed or activated.

Continue on new checked or otherwise admissible origins. The next
source milestone is to confirm remaining coordinates within provider
limits and collect dated effective fixture assignments and alternates.
Manager appointment, injury, workload and historical release data still
need independent attestations. Independent outcomes and the existing
prospective guard remain open.

Checkpoint 0963c31 passed 126 tests and dependency checks. The E26
post-hoc error diagnostic on its unchanged sample attributes pooled
shrinkage's overall minutes loss to starter underprediction (-30.30
minutes) and unused overprediction (+16.61), despite better substitute
MAE (15.50). Predictions and decision rules were untouched. See
research/STARTING_MINUTES.md for cohort counts and comparisons.

## Persistent deployment and separate research origins

From 4ebcd52, prepared the inactive self-hosted GitHub Actions example
with durable local state, an explicit guarded forecast invocation,
independent settlement, and a unique filesystem lock per trial.
Four archived/synthetic runner tests cover idempotent reuse, changed
configuration rejection, guard enforcement, interrupted capture and
cross-process lock contention. Approval, settings, storage, egress
and billing decisions are documented in ops/weekly-runner.md. No
external service or schedule was activated.

The new usage/opponent protocol predeclares 2024/25 GW15–19 usage and
both 2023/24 and 2024/25 GW20–24 event opportunities before fitting.

Checkpoint 4fb7382 passed 128 tests. E31 used the predeclared 2024/25
GW15–19 regime sample. Regime minutes MAE 15.86 improved on pooled
21.76 but trailed trailing-three 13.61. Four matched decision rounds
scored 295 versus Recent Five 292, with fewer 7+ top-25 hits. GW15
was excluded from all decision totals for missing selected labels.

E32 evaluated 7,603 matched fixture-player observations at the distinct
2023/24 and 2024/25 GW20–24 origins. Midfielder goal/assist MAE improved
slightly in both seasons; other outcomes mixed or worsened. No
promotion. E33 acquired all 20 observed ground coordinates with three
bounded cached data batches; the result rebuilds without networking.
Effective assignments for unobserved fixtures and verified alternate
grounds remain open. No deployment or real FPL action occurred.

Checkpoint 576b6a0 passed 129 tests and dependency checks. The
receipt-backed GW13 injury evidence follow-up found eight status
changes but no injured-to-available transition. The returning-injured
regime lacks the timed coverage needed for evaluation. The deployment
guide records measured artifact sizes and the scope of the estimate.

## Hosted deployment decision and new incremental hypotheses

From aa18e83, documented two concrete paths, recommending hosted
Actions with a protected evidence ref at the measured volume and
persistent Linux where precision scheduling is required. Direct
GitHub/AWS/Cloudflare documentation probes returned CONNECT 403.
Provider entitlements and billing require confirmation before activation.
Predeclared 2023/24 GW13–17 with fixed usage blend and midfield-only
opponent arm before running either experiment.

From 902f922, exercised local conditional ref collisions and restore
against a bare Git repository. The stale writer failed and accepted
evidence restored byte-for-byte. No production ledger was created.

The predeclared incremental replay found 176 Recent Five, 180 usage
blend and 164 midfield-opponent points over four comparable rounds.
Across five forecast rounds the 7+ counts were 21, 21 and 22.
GW17 was omitted from all decision totals for missing required labels.
No model was promoted. Integrated comparison and hypotheses are in
research/INTEGRATED_COMPARISON.md.

Verified and retained all 10 GW14 official ground assignments and
prospective Open-Meteo receipts separately from frozen forecasts.
Issue time is explicitly unknown. Temporal admission uses receipt
time. Then audited 80 official team lineups for named managers,
formation changes and observed lineup row changes. Appointment,
injury, workload, set-piece change and direct-duel gaps persist.

Continue when official GW13/GW14 results are checked or a fresh
independent source is available. Keep the GW15 six-hour guard.
Hosted activation requires the repository, retention, protected
evidence writer and billing approvals in ops/DEPLOYMENT_DECISION.md.

Checkpoint 1be7743 passed 132 tests. Follow-up retrieved the public
Cloudflare/GitHub documentation source. It confirms R2 Standard free
allowances, atomic conditional create and separate bucket-lock
retention. Recorded quota/cost estimates and the exact sandbox
contract, including both 412 and 409 duplicate responses. No resource
creation or billing activation.

## Hosted workflow staging and independent anchor

From 26b2e69, staged an inactive hosted cycle and an append-only public
ledger path. Archived fixture tests exercise exact packet binding,
deadline timestamp rejection, absent forecast after a missed window,
immutable reuse and conflict detection. The timestamp contract requires
authenticated GitHub artifact metadata and a matching outer ZIP digest.
Hosted acceptance and activation are not authorized or verified.
Repository and retention steps and minute estimates are documented in
ops/DEPLOYMENT_DECISION.md. Distinct trial sequencing is recorded in
research/NEXT_TRIALS.md without changing the locked protocols.

Checkpoint 0b3d67f passed 134 tests. Tightened independent evidence
timestamp verification with the actual GitHub metadata response Date
and an archived late-response regression. Hosted activation remains
unverified and unapproved. Checkpoint cc08af5 predeclared the continuous
replay. It scored 158/175/189 Recent Five/usage/midfielder net over
four common rounds; all paid zero hits. GW17 stopped the whole
comparison for missing selected outcomes. No chip opportunity cost
was inferred. The new GW14 source-only capture retained nine receipts.
Role revisions show no observed set-piece changes or verified injury
returns. Continue with independently dated contexts and checked
prospective trials. No frozen evidence or guard changed.

## Lower-cost hosted schedule and predeclared ownership origins

From d2c43e2, staged daily source/settlement and reviewed per-window
UTC scheduling. The six GW15 example slots fit the immutable guard.
Added exact owner configuration and acceptance steps. Predeclared
2022/23 GW6–18 and 2024/25 GW29–38 before running longer ownership.

## Ownership attribution and official calendar semantics

From 5385e86, traced the prior midfielder +31 to +22 autosubs and +9
captain extras, with tied 135-point pre-autosub XIs and zero hits.
Retained earlier acquisitions contributed 32 compared with four
under Recent Five. The ledger records timing, bench, vice, bank and
squad. No fixed formulas changed. Official Bournemouth–Luton replay
code 2367698 is Matchweek 17 in the league provider and GW28 in the
pinned FPL table. Never count it as an observed GW17 outcome.

2022/23 stopped at GW6. Prior rows had positive minutes but all
starts zero and could not fit both classes. The strict 2024/25 run
stopped at GW29 for missing outcomes. A separately predeclared,
validated-calendar variant handled four structural blanks and settled
GW29, then stopped at missing retained player 40 in GW30.
A further stale-price carry variant is versioned separately.

The official usage reader recovered 2,691 checked, identity-aligned
labels for 675 players, with actual receipt times. It does not
backdate the labels or activate an independent trial.

## Long ownership, bench and captain diagnostics

Following 3a6c907, the predeclared 2024/25 stale-price sensitivity
settled GW29–38 at 409/408/464 net with 12/12/24 hit points, 31/30/57
captain extras and 8/8/16 autosub points. Closing values, bench forecast
and realized points, absence Brier, invariant bench reversals and
captain pairs, and a synthetic budget stress test are recorded in
research/INTEGRATED_COMPARISON.md. This is exploratory.
The complete replay still depends on archive prices through blanks.

Official match code 2292810 yielded 22/22 joined starters for the
2022/23 fixture-one pilot. Next recover coverage for completed fixtures
needed by GW6–18, record receipts with explicit publication boundaries,
and track GW7 as a distinct calendar case. Add a predeclared replacement
start-label version only when coverage and identity are checked. For
bench and captain decisions, predeclare a genuinely distinct origin and
separate fixed-lineup from budget tradeoffs under a binding budget. Keep
the prior experiments, forecasts and independent protocols unchanged.

Local verification passed 141 tests and 13 subtests. Pip check passed.

## Cached official lineup expansion

From f1b89d9, expanded the 2022/23 pilot to all 50 GW1–5 fixtures.
All returned HTTP 200, matched both FPL team codes and produced 1,100
joined starter IDs. Observed 100 team-level manager assignments and
formation shapes. The deadline for a historical appearance model is
not proved by present-day recovery receipts. The validated final
calendar has 20 blank clubs at GW7, six at GW8 and two at GW12.
The pinned GW7 player CSV contains a header only. Recover GW6 onward
with the cached command, verify an official GW7 deadline and free
transfer treatment, then predeclare any replay using recovered labels.
The strict original 2022/23 result remains at its GW6 stop. Local
verification passed 143 tests and 13 subtests, and pip check passed.

Checkpoint 96ad7bf pushed the 50-fixture acquisition. The next bounded
batch covered all 87 finalized GW1–10 fixtures with both clubs and all
starter identities joined. A fail-closed overlay and predeclared GW6
recovery protocol now stage a separate replay. GW7 remains the next
calendar and transfer-rule dependency after the recovered GW6 test.

Checkpoint a8576ca predeclared the repaired scenario. The recovered
archive bound 1,914 starts across 87 fixtures to positive-minute FPL
rows. The replay settled GW6 at 39 net for each policy, with no hits,
nine captain extras and one autosub point each. Free transfers ended
at 2/1/2 and banks £3.1m/£2.5m/£3.1m. It then stopped at the league-wide
GW7 blank where the player archive has no records. Preserve the stop,
verify historical transfer accrual and the deadline, and recover dated
official lineup receipts for the remaining coverage through GW18.
The recovered bench/captain sample also shows that reversing the
original midfielder bench costs three points, and all captain pairs
remain unchanged. Full suite passed 144 tests and 13 subtests.

## Hosted CI recovery

For 9ec21ae, Actions runs 46881625156 and 46881634218 failed in
`python -m unittest discover -s tests -v`. Both model jobs passed.
The raw log download redirected to
`results-receiver.actions.githubusercontent.com` and the proxy declined
it. GitHub job metadata and check annotations confirmed the failing
step. The exact CI command reproduced two `No module named 'pytest'`
imports locally. The runner also skipped two module-level bench tests.
Converted all three modules to unittest without removing assertions.
The exact discovery command passed all 144 tests. The migration ZIP,
inventory, and deadline audit checks also matched and pip check passed.

## September 2022 official evidence and binding bench costs

After 04a1fb4, hosted push 46905594794 and draft PR run 46905612027
both passed. The predeclaration commit 6bec58a passed both runs too.
Recovered original Wayback bytes for two official FPL bootstrap
snapshots. The confirmed GW7 deadline is September 10 at 10:00 UTC.
The league-wide blank and complete 166-match official lineup coverage
through GW18 are documented in DATA_ACQUISITION.md. The current
receipts yielded 3,652 positive-minute player/fixture joins. Dated
before GW8, the two bootstrap archives also provide captured player
prices. Still require FPL's specific GW7 transfer treatment and
predeadline fixture evidence for a strict continuous replay.

The binding bench scenario exhausted all six budgets exactly. The
full-squad objective changed mean net by −0.0525, +0.15 and −4.04 at
the three caps. The existing retrospective versus prospective boundary
remains. Descriptive 2022/23 coverage found eight observed
manager-to-manager transitions between club fixtures. Within the same
manager, starting lineup changed by 2.11 players on 62 shorter gaps
and 1.95 on 242 longer gaps. This does not establish appointment dates
or a causal congestion effect.

The exact hosted unittest discovery command passed 146 local tests
with the deadline evidence and budget regression. The binding budget
artifact reproduced byte-for-byte on a second execution.

## Midfielder ownership sensitivity and price-admission gate

From 3888e68, the 16-cell 2023/24 grid settled GW29 and stopped on
retained player prices in GW30 in every cell. The differences were
10 ties, four −1s and two +1s. Subsequence evidence is unavailable.
The verified-price sensitivity was separately predeclared at 9d096d0
and settled both rounds at 82 Recent Five and 91 midfielder opponent,
including three extra captain points for the challenger and no hits
or autosub points. These planned squads used verified predeadline
price snapshots and the finalized FPL fixture grid as an exploratory
proxy. Fixture availability at the origin is still unverified.

Reproduce with the three research/tools/midfielder_* commands and
the pinned 2023/24 CSV, fixture and team archives. The summary retains
per-policy stop, net, gross, transfer costs, captain, vice, autosubs,
retention, banks and values. The full local suite passed 147 tests.
Exact next steps are to verify the special GW7 transfer rule and
recover contemporaneous official fixture evidence; extend verified
price coverage only under a distinct predeclaration. Independent
midfielder decision validation needs a future guarded four-origin
block after the prior locked trials and a frozen trial manifest.

Checkpoint eac1818 passed both hosted workflows, 46907919131 and
46907930388. The source-only GW15 weather batch then retained
official assignments and predeadline weather receipts for all ten
fixtures, tested against the exact zipped bytes and coordinate
registry. It did not run forecasting or change the guard. The
paired GW14 official role records showed no status or set-piece
rank changes. The afternoon availability still belongs to GW14.
Next separate early weather receipt from the eligible near-deadline
capture and await the explicit owner hosted acceptance. Manager
appointment dates, injury and international duty chronology,
and genuine contemporary direct-duel evidence are still unverified.

## Locked GW15 execution and manual acceptance

From 661eaa9, the hosted and manual launchers now restore the exact
reviewed forecast source, configuration, official rules, Python and
dependency pins from that Git revision. The subprocess is isolated
from the current checkout. Retained forecasts must match the pinned
configuration seal, model revision and origin. The original files,
deadline and six-hour guard were preserved. A real early invocation
failed at the original window guard with no recommendation. All 149
local tests passed. The offline two-writer evidence rehearsal again
rejected a stale publication and restored the accepted bytes.
Owner setup is documented in ops/DEPLOYMENT_DECISION.md.

119c5f3 passed hosted runs 46910593250 and 46910612992. Separately
prepared the prospective midfielder input and planning components.
They require all three earlier reserved origins, a consecutive
four-round block and matching official price and calendar receipts.
The two policies share a £100m Recent Five opening draft with one
free transfer, then plan from independent purchase basis, bank
and free-transfer state. Tests use synthetic fixtures only. Trial
registration, trusted provenance for opponent-rate inputs, complete
chain sealing and the future official receipts are still required.
No forecast or future trial manifest was created. September 2022
GW7 archive probes provided no new transfer rule evidence. Keep
the incomplete replay and record exact source failures in
DATA_ACQUISITION.md.

Checkpoint f5dadba passed hosted runs 46911042489 and 46911058129.
The separate pinned StatsBomb Open Data final has receipt-backed
international selection, position stints and 21 genuine linked
opponent events. It remains provider-level evidence and has no
verified FPL identity join or historical publication timestamp.
Next, seek independent dated identity bridges and complete
competition-window coverage before deriving workload predictors.
Do not admit present-day discovery as historical availability.

## GW15 evidence recovery and usage-blend preparation

From 8fd1689, exercised hosted UTC dispatch just before and exactly
at 07:30 UTC, just before and exactly at 13:30 UTC, and just after
closure. No live forecast was called. Offline recovery revalidates
the provider timestamp, outer delivery, packet and all ledger bytes,
and rejects altered recommendations. The exact P0 manual checklist
distinguishes synthetic checks from owner-authorized GitHub acceptance.

The distinct usage-blend template is staged without an assigned
origin. It requires a sealed matched role-window predecessor, one
common hypothetical squad and checked predeadline usage labels.
The conservative 80/20 path ran on the previously retained GW14
source archive as a software regression only. The locked GW15
revision and both original trial files remain byte-identical.

Checkpoint 8c3ce42 passed hosted PR tests and models in run
46927929493. The midfielder continuation adds exact FPL endpoint
checks, historical deadline identity and checked fixture joins,
verified minimum group coverage and a new independent registration
and round chain. It retains both purchase bases and checks previous
official outcome coverage before any subsequent round. Tests cover
unidentified sources, early or late publication, coverage, links
and tampering. Real registration and trusted, sufficient input
coverage remain pending the reserved trial sequence and owner
approval. Distinct archived rules probes returned HTTP 503.

The usage pair additionally passed a complete offline freeze rehearsal
in temporary storage from the digest-pinned GW14 receipts. Both
outputs shared the input and opening-state digests, paid zero hits
and selected no chips. The extracted forecasts visibly differ as
expected from the feature path. This did not register or capture
any prospective trial.

## Sandbox acceptance staged

From 8371fc5, prepared the sandbox merge at 4db4986 and retained
inactive workflow and capture copies in this repository. Verified
the new evidence default-branch rules and the named sandbox
environment without accessing secrets. Sandbox push returned HTTP
403 and the Codex installation omits the repository. Exact staged
revision, hosted preflight steps and the current no-run status are
recorded in ops/HOSTED_ACCEPTANCE_REPORT.md. No owner settings,
evidence ref, production scheduling, locked trial or forecast changed.

## Hosted sandbox acceptance passed

From 5d5ddc3, restored connector push access and installed the
manual-only sandbox import at 4db4986. Preflight 46934651421
passed. Run 46934682076 published recoverable evidence, then
exposed an omitted tree argument in the stale-writer test.
Fixed it in sandbox cf30e04, reran and passed 46934738431.
Verified both published packets from a separate fresh clone.
GitHub reports 81 seconds of total runner job time and zero
billed Ubuntu minutes. The original GW15 files, frozen archives,
trial order and draft PR were preserved. The run IDs, artifact
timestamps, digests and append-only ledger chain are in
ops/HOSTED_ACCEPTANCE_REPORT.md. All 164 local tests passed.

## Locked GW15 manual readiness

From 2e5aad9, prepared a dedicated inactive workflow and owner
runbook. The wrapper checks the exact unchanged UTC window, seals
and official receipt origins. Existing ledger evidence counts as
retained only after independent provider recovery. Successful
anchoring also uploads the verified packet for a recovery append
if the first ledger write fails. Unchanged official deadline and
next-event agreement remain mandatory. No sandbox workflow was
installed or dispatched, and acceptance was not rerun.

The isolated rehearsal loads 661eaa9 from Git and runs its exact
plan with archive-backed input, a reduced player pool and a
synthetic clock. The synthetic records are temporary and have
no independent prospective claim. An earlier full-pool rehearsal
exceeded its 100-second test cap. The actual previous sandbox
acceptance ledger was separately cloned, bundled and restored
without an Actions artifact download. Its a1dd65f bundle SHA-256
was 5b7f07516a4fbc081ec9635a1525302cbd42f8b940ee83cb63efec9f0e1ff241.
The future GW15 bundle belongs on owner-controlled independent storage.

## Approved workflow installation and historical rehearsal

From af1aa5a, installed the exact reviewed manual GW15 workflow in
sandbox commit 4473098. The live workflow has no executions.
Sandbox commit 2cfe5b8 contains a separate GW14 synthetic workflow
with the original 661eaa9 implementation and a digest-pinned full
archived player universe. It uses a separate evidence namespace
and cannot certify a prospective forecast. The hosted run is
46937420054. The checked sandbox and development trees preserve
all previous frozen archives, protocols, and the original
launcher. The owner still needs to retain an independently
controlled evidence copy and authorize any live dispatch.

The full-pool hosted GW14 synthetic rehearsal 46937420054 passed
with all 675 archived players. Job time was 158 seconds, including
120.319877 seconds planning and freeze and 0.064095 seconds sealing.
The shadow evidence and attestation were recovered offline from
ledger a0bd73e in a standalone bundle. No prospective run was
dispatched. See ops/GW15_FULL_POOL_REPORT.md for measured phases,
solver observations and the remaining owner approvals.

## Master charter and stable private recommendation

From 68fc205, recorded CHARTER.md and implemented a separate
`python -m fpl_engine.recommend` command with archived and live
official inputs. It combines target-event discovery, rule and
price validation, squad validation, checked results only, Recent
Five and club-match comparisons. No output is written to existing
trial paths. Existing genuine archives can be settled separately.
Missing forecasts remain missing. Checked historical minutes and
starts are descriptive fields, with no champion promotion.

The exact 675-player archived GW14 smoke test used the published
hypothetical squad. FPL's latest checked round in the source was
GW12, with GW13 provisional. Hold projected 83.5 net versus 87.0
with free transfer 4 out and 87 in, leaving £16.5m in bank. This
measures exercised software and projected objectives only. It is
not a genuine forecast or realized point improvement. No cumulative
performance claim follows. The existing provisional champion and
all frozen protocols are unchanged. Full command, validation
examples and the capability matrix are in ops/ON_DEMAND.md.

The next increment adds optional free-only multi-deadline replans
and separate immediate chip comparisons. Both share the same
starting resources. The actual archived GW14 demonstration found
no improvement from permitting one paid transfer. Free Hit carried
its original £12.9m bank and one free transfer. Optional Bench
Boost, Free Hit, Triple Captain and Wildcard are scored as immediate
projections with unknown value of saving each chip, so the champion
still holds them. A read-only live smoke test with the public
hypothetical example also returned 675 player forecasts, the GW14
target, GW12 checked and GW13 provisional. Neither run froze a trial
or measured realized points.

## Comparable immediate and rolling policy scoring

From 697fcdf, audited and kept the stable immediate-net policy.
The opt-in common-continuation audit gives hold, free, rollover
and paid-cap first actions the same hypothetical future replanner
and scoring. It compares timed and digest-bound GW13/GW14 inputs
at both club horizons with the same public hypothetical resources.
The cumulative challenger agrees with the stable recommendation
in every comparison. GW14's one free move adds 3.5 projected net
points, with identical continuation projections thereafter. None
of the paid-cap cases actually took a hit.

The prior-only scenario scoring exercised genuine autosubs and
captain fallback. The experimental captain and bench alternatives
added zero simulated mean points at both origins. The official
bootstrap still marks GW13 and GW14 unchecked. Independent actual
points, starts/minutes calibration and downside are unverified.
No promotion, prospective dispatch, forecast rewrite or trial
order change. See research/DECISION_POLICY_AUDIT.md and
experiments/diagnostics/decision-policy-gw13-14.json for the runnable
audit, explicit gaps and next experiment.

## Receipt-gated appearance comparison

From d6ff0a5, verified both official target rounds are unfinished
and unchecked. Eligible prior labels number 3,360 for GW13 and
2,691 for GW14, with overlap, and there are zero checked target
labels. Implemented separate position-only and recent-player
shrinkage distributions and a receipt/identity-gated chronological
scorer. Calibration and minutes errors remain unmeasured. The
GW14 archive produced 675 player-fixture estimates, captain and
vice zero-minute probabilities of .235 and .227, and no gain
from the separately scripted captain/bench scenario choices.
The diagnostics do not change Recent Five or the private
recommendation path. Research and source constraints are in
research/APPEARANCE_RECEIPT_CHECKPOINT.md.

## Independent historical eligibility and captain dependence

From a3d8c44 verified 2,691 overlapping player-fixture keys and
3,360 distinct keys, with zero revisions in common starts,
minutes or points. None of the earlier rounds GW8–12 has prior
training labels retained by its own deadline. GW13 and GW14
remain unfinished and unchecked. The prior-marginal captain
fallback audit agreed with both stable pairs. Four and five
observations respectively give insufficient evidence for
nonappearance or bench policy promotion. The source failures,
arrays, receipt windows and next holdout are in
research/APPEARANCE_FIRST_AVAILABILITY.md.

### Archived opponent-component comparisons and appearance trial preparation

Base revision `916b034`. Loaded both retained official input archives by
their recorded SHA-256. Verified 120 checked scores per origin and 40
structured matches (80 team lineups, 120 raw source receipts). Kept the
previous first-availability finding: 3,360 unique usage labels at GW13,
2,691 overlapping at GW14, zero independently eligible GW8–12 targets.
No repeat Wayback or Common Crawl probes.

Reproduce with `python -m research.tools.opponent_components`. Recent Five
versus venue/opponent components changed 235 of 675 GW13 projections and
211 of 675 GW14 projections, with maximum absolute differences of 1.03
and 1.54 points. Results and negative findings are recorded in
`research/OPPONENT_COMPONENTS.md`. The archive supplied zero individually
supported prior appearances against either origin's upcoming opponents.
No calibrated gain or realized decision advantage has been established.

Official bootstrap received 2026-12-03 10:05:17 IST (SHA-256
`e3226d12c80cfb3333b750dfc2a192e14d2245cfc55ee75693345d5cc0273fd0`).
GW13 and GW14 both had `finished=false` and `data_checked=false`.
GW14 was next. No settlement or freeze regeneration. The private
recommendation CLI completed a read-only official-input smoke using the
hypothetical GW14 squad, returning Recent Five and three alternatives.
Local checks: 184 unit tests and pip check passed.

`research/FUTURE_APPEARANCE_PROTOCOL.md` specifies evidence for a future
trial without registering an origin. Next: settle the unchanged freezes
when officially eligible. The next independent predictive comparison is
a newly eligible, preregistered paired opponent-component origin, with
the same legal resources and continued chronological separation from the
reserved trials. Historical continuous ownership still needs verified
as-of prices and fixture states where absent.

Extended `6c262b6` with a same-resource GW14 decision audit. From the
same hypothetical squad and one free transfer, Recent Five chose 4 → 87
and captain 295. Opponent components chose 161 → 52 and captain 366.
Recent Five rates the free paths 87.00 versus 85.75. Opponent components
rates them 84.36 versus 88.02. Both paths incur zero hits. Hold, vice,
XI, bench and bank are retained in the output. These are archived-input
decision sensitivities and do not change the stable selector.

After `1d526f4`, bound 12 converted penalties in the retained
structured event receipts to official fixture teams and FPL player
codes. Later GW13 and GW14 ranks agree on 11 rank-one takers and
one rank-two taker in this same cohort. The evidence is conditional
on conversion and does not date pre-match rankings. Next source task:
capture complete prospective penalty attempts and compare with sealed
ranks and on-pitch availability. Dated injuries, international
workload and direct matchups still require documented releases and IDs.

Final local regression for the penalty checkpoint: 185 tests passed.

### GW14 opponent decision attribution

Base `fd04107`. Hosted push and pull request checks for that revision
passed (47036686816 and 47036693874). The official FPL receipt at
2026-12-03 10:13:40 IST (SHA-256
`3fa99e56ad09e4a87e27a7d096b1e7870630d2071f10cf19d457cf2ec4f497a5`)
reports `finished=false` and `data_checked=false` for both GW13 and
GW14. No authentic outcome settled or forecast regenerated.

Run `python -m research.tools.opponent_attribution` to cross-score
the two policies. Recent Five values the opponent free path at
−1.25 relative points (−0.75 captain, −0.50 XI). The challenger
values it at +3.66 (+2.17 captain, +1.49 XI). Neither values a
future bank balance in points. See `research/OPPONENT_ATTRIBUTION.md`
for source limitations and the opponent-exposure double-counting
risk. `research/OPPONENT_PAIRED_PROTOCOL.md` is a draft without
a registered origin. Next independent experiment: predeclare and
capture the fixed paired comparison after reserved trials, then
evaluate exposure centering separately without tuning on its outcomes.

Both free paths preserve 2,380 one-for-one moves at archived prices
under the same position, club and selling-price constraints despite
their different banks. Both use one transfer, so they roll one
forward versus two on hold. Final local regression: 186 tests.

### Opponent exposure normalization

Base `afe179d`. The official FPL bootstrap receipt at 2026-12-03
10:21:48 IST (SHA-256
`5fddcd5bb4f39b8d24de58d44ee94cbc7ad6549b29a43ec8f6b0ed8df9108599`)
reported `finished=false` and `data_checked=false` for GW13/GW14.
No authentic forecast was settled or regenerated. Reproduce the
three-way ablation with `python -m research.tools.opponent_exposure`.
Verified team, opponent and venue for 1,246/1,549 GW13 appearance rows
and 1,246/1,246 GW14 rows. C changed 36/210 forecasts across those
origins and chose the exact same GW14 squad and captaincy as B.
See `research/OPPONENT_EXPOSURE.md` for all nine cross-scores,
five-club-match hold sensitivity, missingness and fit assumptions.
No challenger promotion or new registration. Next: isolate the
denominator at a fresh eligible origin under the existing order.

Local regression passed all 188 tests. Hosted push and PR CI for
base `afe179d` both passed (47037700024, 47037706449).

### Controlled opponent comparison and rotation coverage

Base `7492703` passed hosted push and PR CI (47038623325 and
47038631086). The predeclared common-window and cohort comparison
changed GW14 captain from 295 to 366 without changing transfer,
XI, bench, vice or cash. See `research/OPPONENT_CONTROL_RESULTS.md`.
The independent rotation coverage audit found 58 consecutive
same-manager pairs and zero short-rest pairs (72 hours or less).
No short-rest effect was fitted.

The official FPL bootstrap receipt at 2026-12-03 10:29:52 IST
(SHA-256 `63d50127ecd04ee603c63d40cf74187794dc4f1844126b3ca6122f8767e4e117`)
reported GW13 and GW14 unfinished and unchecked. No frozen result
was settled or regenerated. No new trial registration or promotion.
Next: seek an eligible real short-turnaround cohort with dated
all-competition availability and compare starts and minutes against
last-start baselines before measuring bench and vice decision value.

All 189 local tests passed. Both diagnostics reproduced byte-for-byte.
The recommendation smoke test returned three alternatives for GW14.

### Workload and minutes baselines

Base `29dc237` passed hosted push and PR CI (47039563731 and
47039570212). UEFA, EFL, FA and club routes returned proxy CONNECT
403. League spacing is known for all 20 clubs at both retained origins.
No club had a league gap of 72 hours or less. No real cross-competition
row qualified; D fell back to C for all 1,350 forecast candidate rows.
Per-position projections and the strict evaluation gate reproduce with
`python -m research.tools.workload_usage`.

Official FPL bootstrap receipt at 2026-12-03 10:37:28 IST (SHA-256
`d9acdfd36030e744ecd37f42742843202676322436435233444e9c9b563191b6`)
reports both GW13 and GW14 unfinished and unchecked. Zero eligible
checked target rows. No frozen forecast settled or regenerated.
No rotation or FPL decision improvement claimed. Next, acquire a
verified identity-linked cup or European appearance with positive
minutes within 72 hours of a league fixture, retaining both source
receipt and subsequent checked labels.

All 192 local tests passed. The workload diagnostic reproduced byte-for-byte.

### Availability correction and underlying-event checkpoint

Base `ac7b139`. The private path now masks fixture eligibility before
optimization. A confirmed absence cannot start or get either armband;
the latest public smoke run excluded 179 players, including the
suspension that triggered the audit. Missing and nonzero percentages
remain uncertain. Dated future injury returns are planning estimates.
A double split by suspension end prorates the aggregate forecast.
Private ownership and the pinned GW15 code/protocol were preserved.

Run `python -m research.tools.underlying_event_coverage` to reproduce the
event evidence and goal-component sensitivity. GW13/GW14 supply
1,549/1,246 checked positive-minute single-fixture event rows, with
387 fully joined players at GW14. Replacing realized goal-point
components with source xG moved individual GW14 forecasts by up
to 2.55 points, without touching other point components. This is
an exploratory finishing sensitivity. The origins overlap and no
held-out performance gain is claimed. Official GW13/GW14 were still
unfinished and unchecked at the fresh bootstrap check.

Next: predeclare simple position-specific event forecasts on an
independent origin. Use expected minutes with verified rest evidence,
and compare a shrunk xG goal component and goalkeeper clean-sheet/save
forecast against the champion before accounting for captain and
bench contributions. Workload remains gated on dated competitive
appearances with verified identity.

All 194 local tests passed, pip check passed and the event artifact
reproduced byte-for-byte. Hosted checks for base `ac7b139` passed.

### Position-specific goal and goalkeeper benchmarks

Base `a4cae39`. Reproduce the exploratory matched forecast and
decision vectors with `python -m research.tools.position_event_forecasts`.
The 1,246 verified appearance rows overlap across origins. They
yield 98/387 fully supported goal forecasts and 3/22 keepers.
All six policies chose one identical hypothetical GW14 transfer.
Both xG windows switched captain, with no independently realized
evidence. The 2026-12-03 21:08:55 IST official receipt
(`c646eee02d87a4bcc190ad4b2719a01a823c98613c0ca15124ad1f4098fe5d87`)
still marked GW13 and GW14 unfinished and unchecked. No frozen
forecast regenerated or settled. Draft evaluation design in
`research/POSITION_EVENT_PROTOCOL.md` assigns no reserved origin.

The availability audit clarified permanent versus current
eligibility in the existing path. The recommendation bench now
lists the reserve keeper separately, followed by outfield priority.
Next: capture and cross-score independently sealed event variants
after the existing reservations, and validate goalkeeper save and
clean-sheet calibration with verified shots faced where available.

All 197 tests and pip check passed. The research artifact reproduced
byte-for-byte, and the live read-only recommendation returned three
Recent Five alternatives. Hosted base CI passed on push and PR
(47140052897 and 47140069797).

### Multi-season ability/form and keeper rotation

Base `d71b842`. Three digest-pinned completed-match mirrors yielded
58,872 target point labels in 78 exploratory origins. The shared
prior-only kickoff cutoff and matching are documented in
`research/ABILITY_FORM_FIXTURES.md`. EWMA lowered MAE in all three
seasons, while the older-xG arm's 2023/24 top-20 7+ identification
worsened. No verified historical market or realized ownership result.

The five-fixture keeper preview extends the existing event components.
All 22 supported keepers vary by fixture and 65 of 231 eligible pairs
switch modeled leader. This is a decision sensitivity only. The official
receipt at 2026-12-03 22:43:59 IST
(`fd70e957f0c88f4bc8dc6453824f12f348981b6bb3d538289ee28398d2c30e8a`)
still marked GW13/GW14 unfinished and unchecked. No frozen outcome settled.
Next: verified shots faced and independent sealed keeper rotation and
EWMA tests after the existing sequence. Current recommendation remains
Recent Five and neither research method is deployed.

All 200 local tests and pip check passed. Both new artifacts and the
unchanged predecessor event artifact reproduced byte-for-byte. Hosted
checks for base `d71b842` passed (47141368902 and 47141385715).

### Recovered form decisions and goalkeeper shooting data

Base `7bf888f`, with both hosted checks passed. Recovered the
interrupted replay code, JSON and StatsBomb match metadata. Extended
the replay with leakage regression and actual scoring attribution.
EWMA accumulated +23 points over Recent Five across 70 common
weekly squads, with seasonal differences −12/+18/+17 and all
three block intervals spanning zero. Details are reproducible in
`research/FORM_DECISION_REPLAY.md`. No historical affordability
or continuous ownership evidence.

A new accessible Football-Data path matched 378 team shot rows,
yielding 737 joined keeper full-match observations. Opponent
adjustment slightly worsened the simple save benchmark. A distinct
historical StatsBomb fixture yielded eight direct on-target links.
Neither source establishes predeadline availability on its own.

Official snapshot at 23:22:54 IST on 3 December 2026 (SHA-256
`20242b8e88dac100429a526e33487923d16e4eb5aac0ccc1af7449eb64edfaa5`)
still marked GW13 and GW14 unfinished and unchecked. No settlement
or promotion. Next: sealed same-pair goalkeeper rotation and
EWMA comparisons after existing reservations, with authentic
deadline and checked outcome evidence.

All 202 local tests passed, pip check passed, and both new artifacts
reproduced byte-for-byte. The official-input hypothetical smoke run
returned three Recent Five recommendations. Base CI passed on push
and PR (47160676097 and 47160696427).

### Earlier-round minutes and outfield components

Base `1ceb0fb` integrates the supervisor's completed-review successor.
Both hosted checks passed on `591f5b0` (47167820054/47167831514)
and on the supervisor commit (47176336673/47176348356).
The earlier GW7–12 exploratory cohort avoids reusing the previous
decision target weeks. Longer-role minutes MAE is 18.48/18.88/16.96,
versus 22.54/23.37/21.31 from recent three, with better start Brier
but mixed realized fixed-squad scoring. Longer usage beats Recent
Five by +8/0/−4 on 5/6/6 matched weeks. See
`research/MINUTES_OUTFIELD_CHECKPOINT.md` for reproducibility and limits.

Outfield preview adds five fixture-level component types over 365
players (1,825 fixture rows). Attacking adjustment uses prior
opponent exposure. No cards/bonus model, independent validation,
or change to the operational champion. The 2026-12-04 09:49:25 IST
official receipt (`c71cf99ba216475e5eed63958e5ca89e28778c969a297c1201b19f4b4499bab8`)
still marked GW13/GW14 unfinished and unchecked. No freeze settled
or regenerated. Next: test fresh sealed usage and component
forecasts before scoring rolling and chip decisions, and pursue
dated manager, injury, workload and market evidence.

All 204 local tests passed. Pip check and the private recommendation
smoke test passed. Both new artifacts and the predecessor form and
position-event artifacts reproduced byte-for-byte.

### Scored outfield fixtures and decision attribution

Base `4dedfc3` incorporates supervisor review. Both hosted checks
passed at that base (47277101039 and 47277108603). The outfield
research arms now cross-score hold, free and optional one-hit paths
at one, three and five fixtures, with matching legal resources.
At five, the outfield model declines a hit while Recent Five selects
one. Forecast levels differ materially. This is fixed ownership
after the first action and not actual transfer or chip evidence.

The frozen minutes replay decomposes longer-role deltas of +8/0/−4
into +5/−2/−4 XI points and +3/+2/0 autosub points. No captain or
vice changed. See `research/OUTFIELD_DECISION_SENSITIVITY.md` for
commands and caveats. No status, schedule or role assumptions were
promoted to the operational path.

The 2026-12-04 11:56:55 IST official bootstrap receipt
(`1241219616e7ab7add089bee84acf47334398d02cecb6446747c6efc3614809f`)
still marked GW13/GW14 unfinished and unchecked. Next: independent
sealed calibration before carried ownership and chip evaluation.
Dated injury, managerial, workload and market evidence remains
missing for the required decisions.

Verified 1,825 scored fixture rows and 336 common eligible players.
Mean GW14 points on that subset were 1.96 under outfield versus
2.33 under Recent Five. All 205 tests passed, pip check passed,
research artifacts reproduced byte-for-byte and the official-input
private smoke test returned three Recent Five alternatives.

### Scale accounting, common continuation and checked GW13

Base `be40645` incorporated supervisor review. Both hosted base
checks passed (47289679957/47289688178). The outfield shortfall of
−0.370 per player reconciles exactly, including −0.228 from
appearance and −0.096 from clean sheets. Holding usage at observed
levels produces 2.352 versus Recent Five's 2.334 but leaves
champion top-20 scores below the original. No rescaling or fitting.

With a common post-GW14 continuation, the free five-match
first move agrees and captain differs. Both arms choose the
same paid move if offered. The earlier hit divergence depended
on different tails. Public GW14 follow-up found 31 status
changes and 32 changed chances and prices each across 675 joins.

GW13 is officially checked. All three authentic frozen hypothetical
paths settled at 50 net with identical decisions and zero hits.
The prior-three estimate was 62.88 versus 90.80 for lag. GW14
remains pending. See `research/OUTFIELD_SCALE_VALIDATION.md`.
Next: capture full independently sealed vectors after reservations
for calibration, tail evaluation and decisions. No promotion.

All 207 local tests passed, pip check passed, the retained artifacts
reproduced byte-for-byte, and the private read-only smoke recognized
GW13 as checked while keeping Recent Five and three GW14 alternatives.

### Full forecast packet and top-tail audit

Fetched `84c6e3a` with no later remote supervisor checkpoint at
start. Added byte-reproducible offline packet construction and
strict provider digest, revision and deadline verification. No
prospective trial or provider upload was executed. Hypothetical
candidate, fixture, resource and forecast decisions stay offline.
Preserve identical future horizons by using the common continuation.

The 20 leading prior xG+xA rates all project below the median of
the Recent Five top 20. There are 13 shared top-20 names. That is
forecast compression, without an observed forecasting success.
The official receipt at 2026-12-04 20:23:38 IST
(`55cf10f93171a983a3af5bb72a58f5a57feeb55fb6dcdcf7a6ca6b726871545b`)
confirms GW13 checked and GW14 still unfinished/unchecked. GW13
settlement reproduced. No new independent outcome or deployment.
See `research/FULL_FORECAST_PACKET.md` for the next authorized
seal, source limitations and frozen order.

Rehearsal produced byte-identical packets with 675 player vectors
per arm, 675 usage rows, 1,825 outfield fixture rows and 28 plans.
All 208 local tests, pip check, artifact reproduction and private
smoke tests passed. Both base hosted CI runs passed.

### Standing acceptance batch

Incorporated `d82de93`: read the standing mandate and fixed the
remaining batch denominator in `research/ACCEPTANCE_INVENTORY.md`.
Implemented text input parity, checked fixture joins, packet fixture
coverage, refreshed-deadline comparison and full-packet scoring.

The archived replan example carries one common initial action from
GW13 to GW14. Against holding, the second action improves projected
immediate points from 83.5 to 89.0 using two free transfers.
The paths leave three and one free transfers respectively after
GW14. This is projection sensitivity and no realized relative
gain. Secured synthetic settlement recovers 24 points after
keeper and outfield autosubs and a vice fallback.

Latest official receipt 2026-12-04 20:43:38 IST
(`90f8057e9a1d4cb989253571c145464a1faa28be5949fc5e738424309fd5e2b8`)
confirms GW13 checked and GW14 unfinished and unchecked. The frozen
GW13 report reproduced unchanged. Resume from the accepted checkpoint.
Next independent engineering: public entry history with explicit
unresolved purchase basis, complete DGW fixture point vectors, and
timestamped keeper/outfield source quality coverage. A true provider
seal, checked future results and dated market continuity remain
outstanding outside this engineering denominator.

Accepted engineering gates: 5/5 in the fixed baseline batch. All
213 tests passed, pip check passed, archives and research artifacts
reproduced, and Recent Five smoke passed in both input formats.

### Follow-on — public deadline purchase histories

Added offline purchase-basis reconstruction for a published entry
squad. Deadline and event bounds exclude later transfers, and the
complete caller-provided chip history excludes temporary Free Hit
transactions. Original and ambiguous bases remain unresolved.
Synthetic regression covers the boundaries without retrieving or
publishing private ownership. The provisional champion is unchanged.
Next independent task: audit native fixture-based challengers for
one-to-one double-GW packet export and exact round-sum reconciliation;
retain missing splits for round-only models.

### 7 December 2026 — hosted test repair and fixture-native splits

Hosted runs 47363052983 and 47363064468 failed after the deadline
ownership adapter. The hosted test job uses standard-library
unittest while the new test imported pytest. Converted the test to
unittest. Local workflow-equivalent discovery passed and the
ownership behavior remains covered.

The research packet builder emits schema 2. Its split requires
official fixture coverage, finite native estimates and reconciliation
to the exported round total. Round-only and incomplete splits remain
null. Synthetic doubles cover valid splits, missing and duplicate
fixtures, inconsistent sums and nonfinite estimates.

Official bootstrap fetched 7 December (SHA-256
5418c3170c9cacc469f7c566faf3fa383d4c24a9d3e679c530dfdc852222904a)
still showed GW13 finished and checked, and GW14 neither. No new
settlement. Next executable task: audit fixture kickoff and source
identity coverage for the archived keeper/outfield cohorts, reporting
missing inputs by provider and fixture before comparing models.

### 7 December 2026 — fixture model source coverage

The pinned GW13/GW14 research receipts each join 1,246 historical
appearances. Of 380 scheduled goalkeeper slots at each origin, the
model scored 15 at GW13 and 110 at GW14. Of 2,995 scheduled outfield
slots, it scored 475 and 1,825 respectively. The denominators include
scheduled market players without sufficient model input history.
The player cohorts and receipts overlap. Coverage measures support
for a forecast and cannot measure its accuracy.

Reproduce with `python -m research.tools.fixture_source_coverage`
and compare against
`experiments/diagnostics/fixture-source-coverage-gw13-14.json`.
Artifact SHA-256 is
`ed22738e0f31c4ae3b81d4ead424e36839a7e4bef44bc108f2a5ea93549ad04a`.
The two schema 2 packet rehearsals also matched byte-for-byte
(`322f689f9b783f631aa91df559d372fcba1aa0921ca3a07227ae0ff8410f65a0`).

Next runnable engineering: audit the workload and role-dropout
reasons in `research/tools/position_event_forecasts.py:run_origin`
and break the slot denominator down by missing recent usage,
fixture identity and score receipts. Then test the resulting common
cohort without changing model settings. Independent forecast
evaluation still needs an eligible sealed origin after reservations
and checked outcomes. Historical full-season comparison still needs
dated markets and continuous fixture assignment evidence.

### 7 December 2026 — slot dropout attribution

Both hosted checks for 8418ded passed (47753237364 and 47753243618).
The repeated fixture source audit now classifies unscored slots.
At GW13, historical club or fixture identity accounted for 100
goalkeeper and 1,415 outfield slots. Insufficient usable history
accounted for another 265 goalkeeper and 1,105 outfield slots.
At GW14 the corresponding usage-history gaps were 270 goalkeeper
and 1,170 outfield slots. No missing event stats or venue score
evidence was the first failing gate for those remaining slots.

The keeper preview can now emit independently supported future
fixture rows when the immediate venue score gate fails. This
removes an unnecessary dependency and recovered zero additional
rows in these two origins. GW13 club/fixture evidence admitted
by GW14 cannot be backdated. The updated source artifact reproduced
byte-for-byte at SHA-256
`de3177826a27188704d1fc5cd4cd7e40a4372de680cefe934db7f797d4cfbd43`.

Latest public bootstrap still showed GW14 unfinished and unchecked
(SHA-256 `77ffa47906c39dee1a2c135667a64521b445da0cc8b418af09e63cabad291704`).
No new eligible outcome or promotion.

### 7 December 2026 — equivalent immediate Wildcard objective

The optional private chip comparison now passes the same immediate
captain-aware objective to the Wildcard solver as the ordinary
transfer solver. The existing default chip-planning API objective
is preserved for historical callers. A binding-budget regression
shows the captain-aware optimum can select a different acquisition
from the XI-only optimum, with zero Wildcard hits and preserved
free transfers.

The pinned hypothetical GW14 recommendation used 675 players.
The one-free-transfer option projected 87.00 net with £16.5m
bank. The full-pool Wildcard projected 91.25 net with £18.3m bank
and five incoming players. Both retained one free transfer.
The 4.25 points are immediate projections and omit the opportunity
cost of using a Wildcard. This comparison uses the repository's
hypothetical squad and makes no claim about a private user's team.

Reproduce using the archived command in ops/ON_DEMAND.md with
`--compare-chips --format json`. Next executable milestone is to
cross-score immediate, three- and five-match Wildcard squads with
one common fixed-ownership continuation, alongside the same
ordinary transfer paths. Do not compare an immediate captain
derivation with a rolling objective as if they were equivalent.

The fixed-ownership Wildcard sensitivity now uses the same immediate
captain bonus and per-week XI objective for ordinary and Wildcard
paths. For the archived hypothetical squad, the comparable three-match
scores were 210.63 ordinary and 221.34 Wildcard (+10.71), and the
five-match scores were 304.24 and 319.43 (+15.19). These are projections
without future purchases or chip opportunity costs. The artifact is
`experiments/diagnostics/archived-gw14-wildcard.json`.

Exact next task: cross-score immediate and rolling Wildcard squads
under each common continuation and add binding-budget Haaland
retained/sold sensitivities without changing the unrestricted optimum.
Then test future independent checked paired policies and preserve
the existing GW14 settlement and GW15 dispatch gates.

The transfer solver accepts optional explicit required/excluded roster
IDs for controlled research. The exact optimizer still checks market,
budget, club limits and XI independently. Synthetic regression verifies
retention without a forced start, sale with a legal replacement, and
rejection of conflicting constraints. Empty sets preserve existing
selection. The operational CLI does not impose these sensitivities.
Resume from the current remote development branch and exercise
the constrained solver under the same pinned GW14 champion vectors
for Haaland retained and sold. The existing unrestricted archive
comparison provides the matched control and ordinary path.

### 7 December 2026 — premium allocation and usage evidence

Both hosted checks for 623bf0b and 9479870 passed. The new archived
GW14 comparison uses the operational Recent Five vectors, identical
within-case resources and a fixed post-move squad. It reports later
captain points under a common highest-projected-XI policy. The solver
still optimizes the first captain only. In the repository's public
hypothetical squad Haaland was initially absent. We additionally
constructed a legal market-funded starting squad that owns him at the
archived £15.7m price with £2.7m bank. This is synthetic ownership,
not a recovered manager purchase. Within that case, excluding versus
retaining him projected 91.25 versus 90.00 immediately, 236.73 versus
233.61 across three matches, and 346.22 versus 341.81 across five.
The unconstrained squad matched exclusion on projected net. Captain
points were identical between Wildcard arms. Bank and transfer
trade-offs are in the artifact. Cash shortfall before sales is not
the full future cost of reacquiring a player.

Every player behind the archived usage-history scoring gates had
admitted usage labels. All 274 at GW13 and 288 at GW14 had only zero
minutes in their recent admitted rows. These are genuine absent
outcomes, and they do not establish that no minutes will be played
in the future. Verified team-position pools met the 20-label support
rule for 447 players each week. The remaining 228 used position
pools. League support and observed role cohorts are reported
separately. The league empirical p10–p90 minutes range was 0–90 at
both archives, not a calibrated prediction interval. The diagnostic
does not infer individual attacking rates.

Reproduce with `python -m research.tools.premium_wildcard` and
`python -m research.tools.usage_prior_coverage`. Both artifacts
reproduced byte-for-byte. Latest official bootstrap still marked
GW14 unfinished and unchecked, so there was no new settlement.

### 7 December 2026 — Wildcard opportunity cost at a refreshed deadline

The two-deadline GW13/GW14 research branch uses one starting
ledger, carries purchase bases and bank, and updates the chip
ledger after a GW13 Wildcard. All second actions are independently
optimized on fresh archived GW14 prices and availability. The
summed deadline nowcasts are 179.80 for ordinary twice, 177.80
for Wildcard first, and 182.05 for deferring Wildcard to GW14.
They compare those two specific opportunities and do not estimate
season-long chip value.

Separate retrospective scoring of generated GW13 decisions with
official checked fixture receipts yielded 50 net points on every
path, including one identical autosub and six captain points.
This is not a newly sealed independent trial. GW14 is unscored.
The three postdeadline public receipts were retained in
`/tmp/fpl-gw13-wildcard-settlement` and their digests and receipt
times are recorded in the settlement artifact. The archived
forecast paths reproduce with
`python -m research.tools.wildcard_deadline_paths`.

Next executable engineering: test price-sensitive premium
reacquisition across a sequence, accounting for replacement sale
values and released budget. For a longer retrospective chip trial,
require dated market evidence at every replanning origin and
checked outcomes for autosub scoring. Do not use an unapproved
GW15 forecast or a later price to fill a missing deadline.

### 7 December 2026 — premium reacquisition at captured prices

The premium tool now accepts any official player ID and reports a
one-move buy-back after a sale or exclusion. It carries the transfer
allowance and checks the replacement's basis-aware selling price,
club constraints, affordability and hit cost. It also compares the
next projected net against holding. In the synthetic preowned
Haaland case, the five-match Wildcard exclusion left £17.6m bank.
At captured prices the next projected buy-back sold a £5.7m
replacement, left £7.6m bank, used a free transfer and reduced the
next expected net by 1.88 points. This sensitivity uses frozen
price marks and forecasts. No actual next-deadline purchase price
was supplied.

Resume by using the same one-move comparator on a separately
verified later price vector and by adding predeclared independent
usage-fallback scoring once checked target labels exist. The archives
leave weather, manager changes, transfers beyond the tested
two-deadline path and GW14 realized results unverified.

### 7 December 2026 — checked GW13 usage-prior replay

Compared the fixed league, position, team-position and recent
shrunk estimates with checked GW13 outcomes for 675 matched
player-fixtures. Starts Brier was respectively 0.2197, 0.2177,
0.2958 and 0.1320. Minutes MAE was 35.03, 34.67, 40.57 and
23.71. Among 274 players with only zero minutes in recent
admitted rounds, minutes MAE was 29.39, 28.71, 45.17 and 17.84.
The poorer team-position coverage relies on historical appearances
whose club identity was verifiable and underrepresents absences.
Do not use it as an unconditional operational fallback. The
diagnostic uses one previously observed GW and supports no
promotion. Keep the settings fixed for a distinct origin.

Run `python -m research.tools.usage_prior_replay
/tmp/fpl-gw13-wildcard-settlement` with the preserved GW13 receipt
directory. Resume by acquiring an independently eligible target
after existing reservations or by investigating historical team
registration evidence that includes inactive players. Do not use
observed starting lineups to fill omitted players' clubs.

### 7 December 2026 — match-squad evidence for inactive players

Both hosted checks for 523c058 and c7300a2 passed. Verified the
40 original structured lineup captures against the pinned deadline
archives, including players explicitly named as substitutes. Each
origin contains 354 zero-minute labels with positive match-squad
identity evidence. Another 1,091 zero-minute labels were omitted or
unmapped even where a match sheet exists; GW13 has 366 additional
zero-minute labels without a matched admitted sheet. Omission is
unknown registration rather than evidence of absence from the club.
The two origins overlap. Match squads cannot verify full club
registration, and expanding the team prior to named substitutes
alone still conditions on selection.

Reproduce with `python -m research.tools.registration_audit`.
The GW14 status check again returned unfinished and unchecked.
No new genuine outcome or distinct eligible target was admitted.

### 7 December 2026 — premium buy-back at an independently refreshed market

The new two-market sensitivity carries a common synthetic Haaland
owner from the pinned GW13 archive into the genuinely later pinned
GW14 market. Both recorded market prices are £15.7m. Following the
GW13 sell branch, holding projects 83.50 in GW14, an ordinary
free move 87.00, and a forced free buy-back 81.25. The buy-back
sold a replacement at its verified basis-aware £7.3m selling
price and left £4.4m bank. All three used the same captain.
Retaining at GW13 and then choosing an unrestricted free GW14
move projected 85.25 and sold Haaland. These are archived forecasts
from later prices actually captured before GW14, not live advice or
observed purchase prices for a specific manager.

The rolling solver can now optimize subsequent captain scores
jointly with every XI under an explicit research option. It includes
captain bonuses on later weeks and preserves default behavior.
Re-optimization showed zero additional projected points versus
scoring captains on the earlier XI solutions for both archived GW14
squads and both horizons. The isolated unit case covers a later
captain adding six expected points to the objective.

Reproduce with `python -m research.tools.premium_refresh` and
`python -m research.tools.premium_wildcard --joint-captains`.
The fixed usage replay now accepts any digest-pinned input archive
and still requires official checked outcomes for that origin.

### 7 December 2026 — captain parity in rolling chip opportunity research

Added an opt-in captain-aware mode to chip planning and the season
rollout. Candidate selection uses the same captain valuation for the
ordinary transfer trajectory, the chip opportunity comparisons and
the subsequent ownership states. Reported captain bonus is counted
once for ordinary captaincy and twice for Triple Captain. Existing
callers preserve their objective and the private recommendation
champion remains Recent Five. The synthetic season regression
confirmed the deferred Bench Boost, the one- and three-point
captain additions, and a 60-point gross total.

Next executable engineering is a chip path search that can compare
an opening Wildcard with its own carried-state continuation
rather than valuing all future chip opportunities along a no-chip
trajectory. Start from `fpl_engine/planning.py:plan_chips` and use
`python -m unittest discover -s tests -p test_chips.py` for regression.
For empirical 3–5-deadline validation require one admitted market per
step and checked outcomes. The pinned GW13/GW14 pair is two markets,
and official GW14 was unfinished and unchecked at the last receipt.

### 7 December 2026 — attacking components and minutes ablation

Both hosted checks for 77a4233 passed. A new fixed ablation
isolates older xG, older xA and short-versus-recent minutes on the
existing pinned three-season completed-match archive. It estimates
availability only from prior rows, adjusts minutes on the residual
after observed attacking points, fixes the common pre-origin squad,
and settles all arms with identical XI, captain and autosub rules.
Across 22/24/24 matched weeks, the combined arm changed net by
-6/+34/+32 versus Recent Five. Individually, xG changed net by
-5/+15/+30, xA 0/+7/-31 and minutes -7/+16/-1.
The combined arm ranked 98/107/85 actual 7+ returns against
105/99/88 for Recent Five. No combined within-season block interval
strictly excludes zero. These are observed exploratory cohorts
without independently verified market captures. No promotion.

Reproduce via `python -m research.tools.component_form_replay
/tmp/fpl-event-sources`, or supply an empty source root and
`--download` to fetch the pinned bytes. Official GW14 remains
unfinished and unchecked. No later match outcomes were admitted
into the existing frozen forecasts.

### 7 December 2026 — carried-squad Wildcard comparison

The research solver now enumerates a first Wildcard date along
each branch and reruns the ordinary transfer policy on the actual
hypothetical ownership state after that choice. It includes
captain bonuses each round and preserves basis, bank, transfers and
chip availability per branch. The controlled three-week synthetic
example projects 127 for Wildcard immediately, 111 one week later,
and 98 either in the final week or preserving throughout. These
numbers validate mechanism only. Future market prices are held
fixed, and the comparison omits chip value beyond its horizon.
Reproduce via `python -m research.tools.wildcard_continuation`.

Predeclared predictive extension: run the same fixed component
ablation, with no parameter or eligibility changes, on full
2022/23 from GW13 through season end. The pinned upstream commit
is 7ca01d3821a68ced454cd1f2195be40ed697629b and the verified CSV
digest is b78a6d0456141f9033c32fc4122931baae780ac4a4938683451b1fce7a4fdd15.
This is a distinct season for this ablation and remains exploratory
because historical publication and market availability are unverified
and parts of the season were used in other project workstreams.

### 7 December 2026 — predeclared 2022/23 extension

The unchanged form-component ablation ran on the pinned 2022/23
season and reproduced byte-for-byte. Over 23 matched GWs,
Recent Five scored 1,197, xG 1,216 (+19), xA 1,214 (+17),
minutes 1,192 (-5) and the combined arm 1,196 (-1).
All paired within-season intervals include zero. xG identified 109
actual 7+ scorers in the top 20, below Recent Five's 116. Keep xG
as a distinct research challenger rather than adopting the
combined variant. No independent promotion evidence.

To reproduce, fetch the pinned upstream 2022/23 CSV and run
`python -m research.tools.component_form_replay /tmp/fpl-event-sources
--additional-2022 /tmp/fpl-2022-component.csv`.

Next predictive task: predeclare a later independent matched
comparison of the narrow xG arm. In parallel, build published-at
joins for opponent and venue data using independently captured
fixture calendars. Direct duels require different source coverage
from the 40 audited PL event receipts; see DATA_ACQUISITION.md.

The narrow xG benchmark has an unregistered protocol draft at
`research/XG_COMPONENT_PROTOCOL.md`. Existing reservations and
promotion requirements remain in force. The next executable
prediction engineering is the deadline-bound xG adapter: join older
fixture event xG to each player's checked event rows and preserve
Recent Five for ambiguous fixture or participation evidence.
Use `tests/test_component_form_replay.py` as the component
isolation reference. Live evaluation still requires an eligible
independent sealed event and checked outcomes.

### 7 December 2026 — narrow xG deadline source gate

Implemented and tested the offline adapter for the draft protocol.
It checks archived official usage, exact fixture membership and
agreement with normalized Recent Five scoring rows. The raw
event layer returned 3,057 admissible rows at GW13 and 2,691 at
GW14. Both pinned archives had zero eligible older windows
for the 431 outfield players needing the component replacement.
No xG projections changed. The packet builder did not register
or capture a new trial. Reproduce the coverage result with
`python -m research.tools.xg_deadline_adapter`.

The next runnable acquisition engineering is to prepare a
research-only 12-round history capture that preserves raw receipt
times, independent club identity and checked rounds. The current
public feed history limit is eight and the pinned captures used
five; do not alter the pinned GW15 runner or default champion
capture. Regression should prove that stale, late, missing and
ambiguous older fixtures cannot contribute. Then execute the
unregistered preview on archived or synthetic data. Live trial
approval and checked outcomes remain separate dependencies.

### 7 December 2026 — official GW14 checked outcomes

Both hosted checks for 87a25c7 passed. The official feed now marks
GW14 finished and data-checked. Existing frozen GW14 artifacts
settled without forecast regeneration. The recommendation draft
scored 47 versus its 101 projected net, with 12 captain bonus
and +3 from an autosub. The separate benchmark scored 19 versus
6.25 projected, with eight captain points. Both recorded zero hits
and no transfers. The starting resources differed. Neither draft
retained player prediction vectors, and no private actual squad
was admitted. This result cannot validate a matched policy or
substitute for the user's actual-squad audit.

The unchanged usage-prior replay ran on the distinct GW14 checked
target using its retained predeadline inputs. Across 604 matched
player-fixtures, recent-shrunk minutes MAE was 23.99 and start Brier
0.1312, versus 34.27 and 0.2175 for position and 40.48 and 0.2960
for team-or-position. Over 257 recent-zero rows the MAEs were
20.50, 29.01 and 45.58 respectively. This is an archived-origin
retrospective test, without independent predeadline model sealing.
No production promotion.

Reproduce with `unzip research/sources/official/gw14-checked-receipts.zip
-d /tmp/fpl-gw14-usage-checked` and
`python -m research.tools.usage_prior_replay /tmp/fpl-gw14-usage-checked
--archive research/sources/official/2026-27-gw14-2026-12-02.zip
--sha256 7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c`.

### 7 December 2026 — gated twelve-round source capture

Added the separate `capture_research_history` entry point. It uses
a six-hour predeadline gate, official next-event identity, complete
checked coverage of exactly twelve preceding rounds and immutable
receipt digests. Default capture behavior and the pinned GW15
runner were preserved. Synthetic archive tests exercised twelve
raw receipts, missing checked coverage and stale/early rejection
before opening the network. The narrow xG adapter accepts a
digest-pinned input archive and, in that mode, requires separately
verified historical club identity for every used fixture row.
Omitted or conflicting match-sheet identity leaves the champion
projection unchanged. No live trial was captured.

The strict official archives repeat the fallback finding. The
synthetic twelve-round comparison exercises both an xG change
and a missing-evidence fallback. Next source task: obtain more
predeadline historical club identity evidence to pair with the
new capture. No new official twelve-round trial archive was executed.

### 7 December 2026 — scoring calibration, opponent xG and GW14 decision audit

A fixed position prior and a recent-five empirical mixture now
report marginal probabilities for positive minutes, 60+ minutes,
credited clean sheets, attacking returns, and 5/7/10/15 points.
On 604 matched checked GW14 player-fixtures, shrinking recent
history improved 60+ Brier from 0.20912 to 0.11272 and 7+ from
0.05326 to 0.05285. It worsened 10+ from 0.01949 to 0.02095
and 15+ from 0.00165 to 0.00189. Both arms missed the actual
10+ and 15+ scorers in their respective top 20. These are
marginal calibration diagnostics from one retrospective target.

Fixture 137 kept the same ID, clubs and FPL GW14 assignment but
its kickoff changed from 15:00 to 16:35 UTC. The strict audit
excluded the two affected bench labels and could score captain
regret only. An explicit retrospective same-round revision mode
reconciled the two labels. It still rejects a fixture reassigned
to a different round, changed participants or unfinished results.
In this separate hypothetical comparison, hold scored 40 and
immediate/rolling free scored 25 each, for 15 points of regret
against holding. The champion captain had zero same-XI regret
for all three choices; using the 7+ proxy gave less captain bonus.
The scoring source change did not alter any frozen inputs.

The opponent xG audit identified totals for recorded appearances
across 40 prior fixtures at each origin. Every upcoming club side
had a home/away pair, but none had three matches per relevant venue
for both teams. The official event snapshots also lack shot volume
and linked opposing actors. Do not fit or promote a venue-specific
adjustment on these sparse slices.

Reproduce with `python -m research.tools.scoring_distribution`,
`python -m research.tools.opponent_xg_coverage`, and
`python -m research.tools.gw14_decision_regret
--audit-same-round-kickoff-revision`. The next runnable milestone
is to preserve more provenance-bound historical team-xG and shot
receipts, then predeclare a venue-shrunk model and calibrate it on
a distinct eligible origin. A verified private squad selection
and forecasts are still needed for an actual-manager comparison.

The research collector additionally reconciles each historical
event's explained fixture IDs against the official assignment set,
rejects duplicate player-fixture explanations and checks that each
assigned fixture was finished with a kickoff preceding the receipt.
The default feed retains the original behavior. Next checkpoint
tasks are to verify hosted CI, extend club identity and shots
evidence, and run a separately approved narrow-xG or calibrated
probability trial only after existing reservations. Run the
reproducible offline tests with
`python -m unittest discover -s tests -p test_research_history.py`.

### 8 December 2026 — executor recovery and historical receipt extension

Cloud tools, Git integrity and hosted CI were verified at fb71fb8
(push 47850745905 and draft PR 47850765640). Recovered the exact
owner mandate from its attachment and linked it from the existing
runbook. The 26 remaining baseline objectives and acceptance gates
are fixed in research/MASTER_EXECUTION_INVENTORY.md.

Captured 10 previously absent GW8 match sheets using the checked
GW8 results in the GW13 archive. The new bundle is independently
digest-addressable and keeps actual receipt times. The extended
adapter reproduced the prior strict GW14 counts with the later
bundle excluded. Run `python -m research.tools.xg_deadline_adapter
--archive research/sources/official/2026-27-gw14-2026-12-02.zip
--sha256 7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c
--context gw8 experiments/context/gw8-received-2026-12-08/captures.zip
9eeb25dd2e4b9a5192e54487cd5eedb24bf6309c57eaf10a2f080a9b98c12bcd`.

### 8 December 2026 — checked prediction and decision research package

- Fixed position, recent, and minutes-conditioned points distributions
  evaluated on 675/604 matched GW13/GW14 fixture outcomes. The
  minutes-conditioned CRPS was 0.7694/0.8219 versus 0.7938/0.8463
  for recent shrinkage. The simple position prior performed better
  on GW14 10+/15+ Brier. The two-deadline owned replay uses one
  legally drafted starting squad and checked captured markets.
  Both arms made the same decisions and scored 87 realized net.
- The fixed named-same-manager usage diagnostic had 347/329 supported
  labels. Minutes MAE was 27.67/26.13 versus 27.04/26.19 for unchanged
  recent usage. This is selection-conditioned evidence, with only the
  last observed manager carried forward. No independent improvement.
- GW14 regret attribution: Gabriel 10 to Ajer 2 explains -8 XI points.
  Konsa's 3 instead of Gabriel's 10 as vice fallback explains -7.
  Both made the same captain choice, McBurnie, who did not appear.
  Autosub points and hits were unchanged. This is separate from the
  unequal-resource frozen drafts. The private audit CLI is tested but
  requires the actual deadline selection and official net, and a
  digest-bound frozen alternative for any Wildcard comparison.
- Three-season legacy keeper-shot comparison, chronologically
  ordered completed-match only: opponent-adjusted save MAE
  1.5627/1.5833/1.5728 versus recent 1.5641/1.6444/1.6107.
  No promotion. Official modern receipts are available for future
  origins only. See DATA_ACQUISITION.md for coverage and provenance.

Reproduce with `python -m research.tools.joint_score_distribution`,
`python -m research.tools.joint_score_ownership`,
`python -m research.tools.manager_usage_replay`,
`python -m research.tools.gw14_transfer_attribution` and
`python -m research.tools.official_team_shots`.
Next runnable predictive step: extend the official shot receipt
collector to the ten new GW8 fixtures and build a digest-gated
window for a fixed venue-shrunk shot/keeper comparison. Prove
strict exclusion at the checked archived origins before evaluation.
Later empirical validation needs the next independently eligible
capture and checked outcome. The two current archives do not
support complete twelve-round historical club evidence.

Extended future-use receipt coverage to 70 distinct match sheets
(GW8–14) and 50 official team shot fixtures (GW8–12). The two newer
lineup batches bind to official checked postdeadline receipts and
retain the verified same-round kickoff revision. Existing past
predictions continue to exclude all later captured material. Run
`python -m research.tools.official_team_shots --batch gw8` for the
ten-match expansion. The next evidence task is shots for the
newly admitted GW13–14 sheets, then a fixed timestamp-gated
opponent/keeper feature window.

Verified 20/20 additional GW13–14 team shot receipts with the
same retained fixture identities. The total verified modern
coverage is now 70 fixtures. The venue feature gate requires
three same-venue observations, shrinks by five role-neutral
league venue matches, and binds each side's club, kickoff and
receipt time to the archived calendar. Both GW13 and GW14 reject
all 70 newly collected receipts because they arrived after the
origins. Reproduce with `python -m research.tools.venue_shot_features`.
These profiles remain research-only.

Continuation after this integration: independently verify
additional checked GW3–7 league and all-competition workload
receipts and wire the fixed venue profile into a position-specific
keeper/attack comparison on authorized later inputs. Current
historical markets and prospective coverage still cannot establish
broader continuous decision or promotion conclusions.

### 8 December 2026 — twelve-round source readiness

Recovered all 50 missing GW3–7 official match sheets and their team
shot receipts. Together, the verified sources now cover all 120
GW3–14 fixture identities. The source-only readiness check compared
the captured club codes, checked match receipts, calendar and
availability against the currently recorded official deadline.
It found 40 supported club/venue profiles. Each of the ten listed
fixtures has both clubs' xG, shots and on-target rates, and six
have both set-play rates, with the fixed minimum of three venue
matches. The former GW13/GW14 origins continue rejecting the later
receipts. This run generated no upcoming player forecasts.

Reproduce with `python -m research.tools.historical_context_readiness`.
The match-sheets bundle preserves raw bytes and their receipt
times. Participant omissions remain unknown and preserve fallback.
Next engineering: integrate the fixed for/against team matchup
rates into a separate goalkeeper/outfield research comparator
and verify experimentally on a separately authorized,
independently sealed origin after existing reservations.

### 8 December 2026 — fixed venue-shot replay

The predeclared two-origin comparison used 20 club-side outcomes
each. Relative to league venue means, shrunk matchup shot-on-target
MAE moved from 1.7124 to 1.6920 at GW13 and from 2.0065 to 1.9352
at GW14. xG MAE worsened 0.4953 to 0.5115 and 0.5092 to 0.5391.
Clean-sheet Brier worsened 0.1571 to 0.1625 and 0.1908 to 0.1966.
No clean-sheet or attack uplift is supported. The matchup shot
signal remains an exploratory keeper research candidate. The
receipt dates prohibit using it as historical predeadline evidence.

Run `python -m research.tools.venue_shot_replay` against the
retained archives. The next independent evidence task is to join
true goalkeeper starts and minutes to shot-facing opportunities,
keeping team shot totals separate from direct shot-to-player links,
then evaluate the fixed shot rate on a distinctly eligible sealed
origin. Further parallel tasks are cross-competition workload
identity and extended profitability across checked legal markets.

The historical goalkeeper opportunity join recovered 230 full-match
starts by 23 keepers across the twelve verified rounds. Each record
binds the named keeper and club to official FPL fixture minutes and
an admitted opposing team shots-on-target count. Single-fixture
starts require 90 recorded minutes and a reconciled save count.
Use `python -m research.tools.keeper_opportunity_coverage` to
reproduce. This is a team exposure proxy, not a source of individual
shot links or an upcoming player forecast.

Next executable model step: use those verified full-match starts
as a fixed support gate for the venue-shot keeper save rate,
paired with a simple recent-save baseline and matched legal
captain/bench scoring. Keep clean-sheet priors separate after the
negative venue xG diagnostic. A distinct or authorized sealed
validation target still needs its checked outcome. Also continue
independent dated cross-competition workload acquisition, and
continuous market capture for untouched ownership evaluation.

### 8 December 2026 — interrupted packages recovered

Verified remote and clean tracked baseline 743a6ad, successful hosted
push/PR and a single shared worktree. Recovered the four agent
packages plus the goalkeeper work from untracked files. Re-executed
all four research modules and matched their saved JSON byte-for-byte.

- Keeper venue-shot replay lowered saves MAE from 1.786 to 1.582
  (19 GW13 keepers) and from 1.951 to 1.855 (20 GW14 keepers).
  All legal matched two-keeper pairs yielded +10/+25 total points
  across 231 overlapping pairs per round. These are exploratory
  completed-match cuts because the shot receipts postdate both origins.
- Fixed outfield event and minutes/venue ensemble compares
  per-position calibration and 7+ ranking on archived checked labels.
  Predictive scores remain retrospective. No champion change.
- Checked continuous owned chip replay scored 87 net for both
  ordinary paths over two markets, 78 for early Wildcard or Free Hit,
  94 for late Wildcard or Free Hit and 97 for later Bench Boost.
  No paid hit was chosen. These are realized counterfactual outcomes
  on hypothetical ownership, not independent chip policy evidence.
- Manager inventory validates 240 verified fixture sides, 22 managers
  and two observed club manager changes. The league-only lookback
  does not provide positive short-turnaround workload for the next
  slate. Cup and international participation remain unknown.
- Recovered and completed the offline packet qualifier. The archived
  GW14 packet qualified all 675 candidates and 28 matched decisions.
  It validates price, purchase basis, bank, free transfers, XI, venue,
  armbands and available native fixture sums. Schema 2 settlement
  requires the qualifier as well as the existing provider attestation.
  The offline rehearsal asserts neither publication nor trial approval.

The next independent acquisition package is to extend unique
historical player and fixture matching for timestamped cup and
international workload. No prior receipt was backdated and no new
prospective reservation or account action was performed.

Completed the strict keeper-window wiring. It takes the latest
timestamp of the underlying checked event, match-sheet identity and
team-shot receipt, reconciles the fixture and falls back to Recent
Five when the required history is absent. Regression exercises 230
real timestamped records against the earlier GW14 deadline and
admits none, with unchanged strict keeper forecasts. The next
independent test requires an eligible cutoff with both confirmed
keeper exposure and official checked outcomes. The reserved GW15
trial was not changed or executed.

### 9 December 2026 — management source transitions and gate tracking

Started from c063ab1 with a clean checkout and both hosted checks
passing (48090949253, 48090965409). Added separate implementation,
executable verification, data readiness and independent validation
columns against the existing 26 gates. Full acceptance remains
1/26. The observed manager tactics audit covers 240 fixture sides,
218 comparable same-manager lineup transitions, 34 formation changes,
446 starters changed and 1,061 recorded substitute entries. All
240 directed manager pairings have one observation each. Do not fit
manager-opponent effects to a single meeting. Appointment dates and
all-competition selection remain outside this evidence.

Reproduce via `python -m research.tools.manager_tactics`.

The fixed Monte Carlo comparison reused the checked GW13/GW14
cohorts (675/604 players). Sharing club ranks in half the draws
worsened marginal CRPS by 0.0026 and 0.0047 points respectively.
Multivariate energy-score change was -0.089 and +0.224. These
two origins do not support adopting the shared-rank sensitivity.
Reproduce with `python -m research.tools.club_dependence_audit`.

The fixed-cohort review binds exact origins and decision arms to
independent registration evidence and qualifies and settles each
origin separately. Missing outcomes withhold complete-cohort net
points. The GW14 rehearsal reproduced 675 qualified market players
and 28 decisions with no outcome scoring or authorization assertion.
See research/SEALED_ORIGIN_BATCH.md. The new chronological ensemble
calibrator rejects labels unavailable at each fit origin, requires
multiple distinct training deadlines, and withholds incomplete
target-cohort metrics. Its synthetic verification is software only.

### 9 December 2026 — workload evidence and fixed cohort integration

The cross-competition path joins separately timestamped fixture,
appearance and temporal player/team bindings before computing rest
since kickoff/finish and observed minutes or matches over seven days.
It rejects ambiguous associations and keeps an omitted row unknown.
The strictly admitted short-turnaround keys feed the existing usage
research arm. The pinned Euro final replay verified 22 starters and
seven substitutes who played. It reproduced after a fresh download,
but admits zero FPL rows without an explicit kickoff offset, independent
player bridge or original predeadline receipt. UEFA/ESPN probes were
blocked by proxy CONNECT 403. StatsBomb source redistribution is
restricted; use the pinned fetch described in research/WORKLOAD_USAGE.md.

Next runnable step: acquire a recent domestic cup or international
fixture with explicit offset, provider player IDs and authentic
appearance times, establish a uniquely dated FPL player bridge, and
exercise the new receipt path on those actual records. In parallel,
continue the sealed cohort and longer ownership replay work when
independently admitted inputs exist. No reserved trial was changed.

### 9 December 2026 — football intelligence priority and immediate prediction

Recovered clean remote 0f1d839 and verified both pending CI checks
(48226955564, 48226963090). Stored the owner's football-first
priority alongside the standing mandate. Existing 26 acceptance
gates and promotion requirements remain unchanged.

The fixture forecast export combines retained official usage, event
means and a fixed points distribution. Each slot states fallback,
source support and uncertainty. Blank points are zero only on a
verified blank, with double-week marginal availability left unresolved.
The two archives each report 491 forecast-supported and 184
confirmed unavailable players. GW13 has 669 complete five-fixture
histories. Neither archive offers eight or twelve complete fixtures.
Reproduce via `python -m research.tools.player_fixture_forecasts`
or `--full` for actual vectors.

The exploratory form study learned convex 1/3/5/8/12 weights only
from prior seasons. The candidate gained 14 and 26 realized points
over Recent Five on matched redrawn squads across 24 checked-label
weeks apiece, lowering supported-row MAE from 1.091 to 1.067
and 1.075 to 1.052. Both paired intervals span zero. Historical
markets and source publication times remain unverified. Reproduce
with `python -m research.tools.form_window_walk_forward /tmp/fpl-event-sources`,
using the same pinned source bytes as the ability-form replay.

Team tactical proxy coverage extends the retained 120 official
fixtures without additional provider downloads. Possession,
final-third entries and opponent-box touches are complete across
240 sides. Fast-break shots and set-play attacks are incomplete
and missing provider fields stay unknown.

The match-first goals candidate uses checked venue-level scoring
rates as a team budget, then allocates goal involvement by prior
minutes and goal propensity. It slightly improved goal-event Brier
versus direct goal rates, but both worsened goal MAE and missed
the champion in the hypothetical continuous two-market replay:
76 match-first and 75 direct versus Recent Five's 87. These were
already observed rounds. Reproduce with
`python -m research.tools.match_first_goals`. No promotion.

The matched Dream Team replay scored 51 and 40 for the £100m
Recent Five squads, against 51 and 44 for the fixed minutes hurdle.
Both unrestricted XI policies scored 48 and 34. Hindsight ceilings
of 132 and 157 apply to the checked, buyable cohort. The optional
private-ownership comparison was not run. Reproduce with
`python -m research.tools.dream_team_benchmark`.
Next executable study: assess whether observed team tactical
channels repeat across chronological fixture blocks before proposing
them as predeadline player forecast inputs.

The team-channel study fitted GW1–6 and scored subsequent fixtures
with at least two prior club/venue records. Shrinking to the
league/venue mean improved possession MAE from 11.11 to 10.42 on
160 sides. Box-touch MAE worsened from 9.17 to 9.30 and fast-break
shot MAE from 1.05 to 1.10. Completed-match archives lack
independent historical publication evidence. These results
qualify source coverage and proxy stability only. Next experiment:
predeclare a receipt-gated attacking-channel comparison and use
a common future capture with player outcomes and legal decisions.

Remote checkpoint `74a917a` contains the football-first implementation
and archived comparisons. The official bootstrap recheck on 9 December
confirmed GW13 and GW14 both finished and data-checked. The existing
GW14 checked settlement was retained because its archives were already
scored. Its two hypothetical decisions started from different resources.
It cannot establish the user's actual result or a matched policy gain.
The next attacking-channel experiment is specified in
`research/TACTICAL_CHANNEL_PROTOCOL.md`. Run it only at an eligible
unreserved origin, after completing its isolated forecast adapter.

The attacking residual estimator now enforces minimum sample size,
training-only standardization, fixed shrinkage and neutral fallback.
Two focused regression tests passed. Next, bind as-of team profiles and
prior-only player component residuals to the estimator through the
existing fixture identity and receipt gates. No archival or prospective
performance has been measured for this model.

The attacking-channel research join now verifies receipt digests and
cutoffs, exact fixture sides and kickoff, checked completion, and
effective player club membership supplied by a trusted label adapter.
It rebuilds each training feature from receipts preceding that round's
historical cutoff and falls back to Recent Five when support is missing.
Five focused tests passed, including deterministic ordering, mismatched
fixture sides, late receipts and leakage through historical profiles.
No independent fit or prospective run has been made. The next runnable
study is the cached cross-season form/minutes/event ablation.

The retained official possession adapter admitted 120 checked fixture
pairs before the GW15 calendar cutoff, and zero before GW13 or GW14.
This was source-readiness only. Neither a GW15 forecast nor a trial ran.
The existing official match and statistics validators preserved raw
endpoint, provider ID and digest verification.

The player-signal ablation fits each position on earlier seasons only.
Across 24 redrawn common squads in each of 2024/25 and 2025/26, Recent
Five scored 1154 and 1253. Form alone scored 1189 and 1273, form plus
minutes 1191 and 1273, minutes alone 1160 and 1240, xG/xA alone 1163
and 1195, and all signals 1190 and 1254. Adding minutes worsened
full-support MAE over form alone in both seasons. In 2025/26, the
xG/xA-only arm averaged 3.42 top-20 7+ hits and 1.46 10+ hits versus
3.65 and 1.65 for Recent Five. The net-points interval for xG/xA alone
was entirely negative in that season. The paired intervals for form
and the combined arm include zero in both seasons. Historical
publication and acquisition prices remain unverified, and these
seasons were previously observed. No change in champion.

Reproduce with `python -m research.tools.tactical_source_readiness`
and `python -m research.tools.player_signal_ablation /tmp/fpl-event-sources`.
Next executable step: align direct, opponent-adjusted and match-first
vectors at common checked markets and cross-score their legal XI and
transfer decisions before any fresh trial is considered.

The four-arm goal-policy comparison admitted 216 GW13 and 491 GW14
players to every goal-replacement arm, with champion fallback for
others. Cumulative carried net points were 87 Recent Five, 75 direct,
76 venue/opponent, and 76 match-first. The same-budget draft scored
51/40, 51/37, 54/31 and 51/36 respectively. Match-first and
venue/opponent identified three rather than two checked outfield
7+ scorers in GW14's top 20, but both lost carried points and found
no 10+ scorers. Their GW14 captain and one transfer differed from
Recent Five. Cross-scoring reverses model preferences, so projected
gain offers no independent support. Both origins were already observed,
and the ownership state was hypothetical.

Reproduce with `python -m research.tools.goal_policy_comparison`.
The next distinct research task is to find a traceable historical
player event feed for roles, chances and set pieces with stable
player-fixture IDs, then test incremental decision impact. Existing
completed-match xG/xA does not establish those features or their release
timing. The tactical challenger still requires predeadline training
receipts from earlier origins and a reserved-order-compatible capture.

A distinct player-event source pilot found a public, licensed 2017/18
Wyscout derivative. The 380-fixture index and one matched event file
were fetched at a pinned revision and verified by digest. The sample
supports player-level shot and set-piece event extraction within the
provider namespace. The next runnable investigation is a multi-match
role and set-piece stability audit after independently binding the
historical FPL player/fixture identities. No direct duels or
predeadline predictor rows were admitted. Reproduce using the pinned
URLs in `experiments/diagnostics/wyscout-event-readiness.json` and
`python -m research.tools.wyscout_event_readiness INDEX SAMPLE`.

The 2017/18 Wyscout pilot also reconciles one candidate FPL fixture
by kickoff and score against a separate pinned completed archive.
Sixteen of 28 observed players match unique normalized names on the
same side with positive minutes. Twelve remain unmatched. The 2017/18
teams.csv endpoint returned 404, and no authoritative cross-provider
IDs were established. The links remain exploratory candidates and
are not accepted as prediction features. Reproduce with
`python -m research.tools.wyscout_fpl_crosswalk SAMPLE FPL_CSV`
using the pinned paths in the two source artifacts. The continuation
is to obtain a dated historical team map and an authoritative stable
player identifier bridge, then quantify multi-match coverage.

### Standing mandate and private Dream Team comparison

The owner mandate is now durable in `STANDING_FOOTBALL_DEVELOPMENT.md`.
The offline private benchmark settles hold and the evaluated legal
actions with the same checked outcomes. It decomposes hold delta,
vice fallback and regret against an exact lineup/bench/armband solve
within each evaluated post-action squad, charging the same hits and
applying the same chip. The candidate actions are a restricted set,
so this is not a global transfer oracle. Three focused tests passed.
Actual owner inputs remain unavailable and no private result is claimed.

### Official reference and older-form attribution

Official FPL `ep_next` covered all 675 raw player rows at both
retained predeadline origins, with 491 common checked and supported
players each. The archive binds field bytes to the provider's
advertised next-event markets. Original field publication and model
internals are unknown. On this common initial squad, Recent Five
scored 49/38 carried net vs official 44/25. The official field
scored 46/45 in unrestricted XIs and 42/47 in budget drafts,
versus Recent Five 48/34 and 51/40. GW13 top-20 7+/10+/15+
hits were official 4/1/0 and Recent Five 5/3/1. GW14 hits were
4/0/0 and 2/0/0. Carried captain bonus was official 2/2 and
Recent Five 6/6. These are separately constrained comparisons
of observed targets, not independent promotion evidence.

The fixed older-own form prior gained 58/-21/38/16 across
2022/23–2025/26, totaling 91 net over 93 common-squad weeks.
Attribution is +41 starting XI, -13 autosubs and +63 armbands.
The position-peer prior gained eight points overall. Own-older
uncertainty excluded zero only in 2022/23. These previously observed
completed-match cohorts lack verified as-of market publication.
Recent Five remains champion.

Reproduce with `python -m research.tools.official_points_benchmark`
and `python -m research.tools.position_form_attribution /tmp/fpl-event-sources /tmp/fpl-2022-component.csv`.

The four-season fixed-XI armband crossover isolated the older-own
prior's +91 into +63 from armband ordering alone on the champion XI
and +28 from XI/bench changes with the champion armband ordering.
The interaction was zero. The armband-only change was +30/-7/+23/+17
by season. This identifies an armband ordering hypothesis without
selecting a new champion or changing the optimizer.

### Modern player-level source checkpoint

The official commentary pilot verified all ten checked GW14 fixtures
and 217 unique FPL ID links. Five fixtures reconcile both shot totals
on both sides. Those fixtures have 75 uniquely mapped shooters.
There are 71 mapped positive shooter–keeper links across the ten
fixtures; an unobserved event remains unknown. All ten receipts are
too late for original GW14. They qualify by receipt timing against
the GW15 cutoff, without running a forecast or touching its lock.
No player xG or complete set-piece exposures are supported.

Reproduce with `python -m research.tools.player_commentary_evidence /workspace/scratch/fpl-player-commentary-gw14`
and `python -m research.tools.player_commentary_readiness /workspace/scratch/fpl-player-commentary-gw14`.
The next runnable data task is to add a distinct batch of checked
recent rounds to measure repeated player and fixture coverage, with
no claim of historical feature availability before actual receipt.

The two-round commentary expansion verified 20 fixtures. Seven
fully reconcile both sides, with 97 mapped shooters and eight
positively observed in multiple reconciled fixtures. There are 126
mapped positive shooter–keeper links. Neither original GW13 nor GW14
has eligible commentary receipts. Future eligible research can use
these as timestamped event evidence, with sparse and negative evidence
kept separate. The next runnable action is a bounded expansion to
GW8–12 using the existing bound match sheets and team shot receipts,
then evaluate whether position or team aggregation yields a usable
exposure denominator. The locked GW15 trial remains unchanged.

Reproduce with `python -m research.tools.player_commentary_readiness /workspace/scratch/fpl-player-commentary-gw14 --gw13-cache /workspace/scratch/fpl-player-commentary-gw13`.
No new acceptance gate or independent performance result is claimed.

The commentary effort now covers GW8–14. GW11's original 100-row
request failed twice with HTTP 504. A supported 50-row page size
recovered that batch, with page size bound to each manifest entry
and consistent across the cursor chain. One GW10 fixture, FPL ID 91,
remains excluded because the returned pages duplicate commentary
rows. Across 69 verified fixtures, 28 reconcile both sides' shot
and on-target totals. Those fixtures contain 248 mapped shooters,
120 observed in at least two reconciled matches. The larger set
provides 420 explicit mapped positive shooter–keeper links.
All receipts are genuinely later than the evaluated historical
origins. No GW15 capture or trial ran.

Reproduce the seven-batch report using
`python -m research.tools.player_commentary_readiness /workspace/scratch/fpl-player-commentary-gw14`
with `--gw8-cache` through `--gw13-cache` pointing to the matching
`/workspace/scratch/fpl-player-commentary-gwN` directory. Use
`/workspace/scratch/fpl-player-commentary-gw11-small` for GW11.
The next runnable step is an exploratory player shot-share versus
role-prior diagnostic using the complete-reconciled subset with
explicit selection-coverage reporting. For independent evaluation,
obtain later sealed forecast and checked target receipts. The
existing 26 gates and champion criteria remain fixed.

The conditional shot-share replay used only the 28 fixtures where
both team shot metrics reconciled on both sides. Among 424 positive
player-fixture rows, 176 had prior own and peer coverage. Role-only
MAE was 6.65 percentage points, compared with 8.56 for own recent
positive share and 6.87 for fixed role shrinkage. The simple role
prior led on every scored round. Conditioning on positive observed
shots excludes zero-shot predictions, and all receipts arrived
after the historical targets. This supports neither using this
feature in player scoring nor claiming an independent result.

Reproduce with `python -m research.tools.commentary_shot_share`
and the same seven `--gwN-cache` paths recorded above, including an
explicit `--gw14-cache /workspace/scratch/fpl-player-commentary-gw14`.
Next football research task: establish player-level shot exposure
by reconciling lineups, substitutions and minutes to complete event
counts, then predeclare the prospective capture and forecast test
without changing the existing trial order. The conditional positive
share result supplies a rejection control for complex formulations.

### Matched position-event decision replay

Recent Five scored 49/38 carried net points on GW13/GW14, compared
with 49/42 for position-event scoring and 49/48 with the additional
venue terms. Each arm started at the same hypothetical ownership
state and used free transfers and its own carried squad. The
event arms shared 93/358 supported players at the two origins;
other projections retained the baseline. The venue comparison
varies outfield opponent attack exposure and keeper concession
rates. Outfield clean sheets and appearance points are common to
the two event arms. At GW14, legal £100m drafts scored 40, 45 and 53,
respectively, and top-20 7+/10+/15+ hits were 2/0/0, 4/1/0 and 5/2/0.
The venue arm changed one GW14 signing and the captain relative
to the other event arm. These observed checked markets do not establish
independent performance or justify promotion. Reproduce with
`python -m research.tools.position_event_decision_replay`.


With the same GW14 starting ownership, holding scored 44. The
Recent Five transfers scored six fewer points than hold; the
position-event arm scored two fewer and the venue arm four more.
The venue arm's +10 over Recent Five decomposes to +11 from the
different post-transfer squad under Recent Five selection and -1
from the armband switch. Its XI/bench step added zero. This ordered
decomposition is specific to one observed decision.

### Captaincy-only season-ordered replay

On identical Recent Five XIs and benches, replacing only captain and
vice ranks with a fixed own-older prior gained 30/-7/23/17 bonus points
from 2022/23 through 2025/26 (93 weeks). The walk-forward fit chooses
from five weights using earlier-season captain bonuses only and
selected 0.375 in all three later seasons, gaining +33 across 70
weeks. The checks record position picks, paired intervals and
hindsight regret. These historical seasons were already observed.
On the two checked archived XIs, official ep_next earned 8 bonus
points versus 12 for Recent Five. Neither archived origin had the
older player window, so that comparison excludes the older prior.
Reproduce with `python -m research.tools.same_xi_captaincy /tmp/fpl-event-sources /tmp/fpl-2022-component.csv`.

### Checked shot-denominator replay

87 of 140 sides reconciled official attempts and on-target totals,
stable player IDs, checked starts and minutes, and provider starters
and on/off substitutions. The checked exposure cohort has 1,345
positive appearances, with 700 explicitly supported zero-shot
rows. Unverified and nonappearing rows are not populated with zero.

On 947 chronologically eligible retrospective targets, role,
individual and shrunk attempt MAE were 0.771/0.900/0.745 with
observed exposure as a scoring offset. With only prior positive
minutes for exposure, MAE was 0.842/0.867/0.815. Shots-on-target
MAE was 0.361/0.366/0.351 and 0.381/0.360/0.370 respectively.
The best on-target model therefore changes with the offset.
Both cohorts condition on verified positive target appearances.
No original historical origin admits training rows under actual
receipt-time gates. Reproduce with `python -m research.tools.commentary_exposure`.

### Opponent adjustment on verified shot exposure

Used the same prior-positive-minutes offset and player shrinkage,
then multiplied rates by a role-specific opponent factor with at
least two distinct historical fixtures and five pseudo fixtures.
Across 947 common retrospective targets, 674 had opponent support.
Attempts MAE moved 0.8146 to 0.8088, while shots-on-target MAE
worsened from 0.3699 to 0.3714. Defender and forward on-target
errors worsened, and midfielder errors improved slightly.
Strict receipt-only training remains empty. Reproduce with
`python -m research.tools.commentary_opponent_rates`.

The official calendar still marks GW15 upcoming and unchecked.
No live high-scorer forecast was produced. The next runnable path
is to verify timestamped team exposure and expected minutes at a
later authorized origin, then apply the existing sealed ranking,
point settlement and champion promotion gates. Further independent
historical development can extend verified modern exposure to
additional rounds and evaluate event-to-FPL-point mappings without
backdating their receipts.

The additional opponent terms were isolated in a 2x2 keeper/outfield
factorial. The +6 GW14 carried difference versus position-event
scoring came entirely from the outfield terms, with no keeper
effect or realized interaction in this path. In the separate
£100m draft the four arms scored 45 (neither), 52 (keeper only),
42 (outfield only), and 53 (both). Different draft resources
lead to different decisions. Neither pattern proves independent
value. The fixed older captain prior's four paired intervals all
include zero.

The seven-round exposure audit separately counts shortages, excess
descriptions and withheld official totals. Compared with official
reports of 1,935 attempts and 615 on target, the accepted exposure
sides omit 777 and 252 events respectively. In side-by-side
comparisons, descriptions fall short by one attempt and 20 on-target
events while exceeding official counts elsewhere by 48 and 12.
The rejected missing-commentary fixture supplies another 28 attempts,
12 on target, whose player allocation remains unknown. These figures
quantify coverage gaps rather than individual event errors.

Continuation: collect and reconcile additional checked modern fixture
batches around later deadlines with actual receipts. Then bound
expected minutes and market eligibility on a fresh authorized target
before appraising shot rates, opponent terms or older captain ranks
for prospective promotion. Latest checked match point evidence remains
GW13/GW14. No GW15 prediction or trial registration took place.

The first older-round expansion added GW7 from separately digest-bound
checked FPL event labels, official lineup and shot receipts, and a
50-row commentary capture. Thirteen of 20 sides qualified. The
separate GW7–14 diagnostic has 1,545 appearances including 809
zero-shot rows. On 1,137 matched retrospective targets with prior
minutes, shrinkage attempts MAE was 0.8185 vs role-only 0.8478;
on-target MAE was 0.3611 vs 0.3725, with individual history at
0.3636. The earlier GW8–14 variant retains its different on-target
ranking and original artifact. No new strict training rows qualify.

Reproduce with `python -m research.tools.commentary_exposure --include-gw7`.
Raw commentary is retained under `/workspace/scratch/fpl-player-commentary-gw7`.
The next offline data path is to add the similarly checked GW3–6
fixture groups using the same receipt rules, preserve cohort
sensitivity and then test whether goal and high-return estimates gain
incremental value under eligible appearance forecasts.

The GW3–6 expansion retained a complete set of fixture receipt
manifests from the official feed and used separately bound checked
FPL appearance labels. Across GW3–14, 140 of 240 team sides
qualified, yielding 2,165 player appearances with 1,130 verified
zero-shot outcomes. On 1,736 retrospective comparisons using only
prior minutes, role/individual/shrunk MAE was 0.8505/0.8675/0.8212
for attempts and 0.3815/0.3761/0.3709 for shots on target.
The new coverage did not make any original deadline eligible for
strict receipt training. Original seven- and eight-round artifacts
remain reproducible. Use `python -m research.tools.commentary_exposure --first-week 3`
to reproduce the extended artifact.

Next experimental task: combine a predeclared shot-rate model with
a separately forecast minutes distribution and verified roles on
a future authorized capture. For a further offline step, use the
expanded cohort to test goal conversion calibration while retaining
nonappearances and posterior game evidence as distinct categories.

The extended goal-conversion study compared equally shrunk direct
goals and a fixed on-target rate × role-adjusted conversion model.
Both use only prior positive minutes for exposure. On 1,619 matched
appearance targets, direct vs two-stage goal MAE was 0.1690 vs
0.1705 and one-or-more goal Brier was 0.07517 vs 0.07463. Ranking
by expected goals identified 48 vs 52 realized 7+ returns across
the weekly top-20 checked-appearance subsets. This is not a market
recommendation metric. The strict receipt version scored zero rows.
Reproduce with `python -m research.tools.commentary_goal_conversion`.
Next offline research task: add a point-score comparison with
season-specific goal, clean-sheet and appearance weights on the same
supported inputs, using separately modeled nonappearance. Reserve any
candidate comparison for a later authorized sealed target.

### 10 December continuation from reviewed checkpoint

Fast-forwarded the clean local branch from 908f2e3 to 86c6a1f
after confirming both hosted checks passed. No uncommitted agent
work required recovery. The cached commentary batches and historical
season files remain present. The previous position-event, shot and
captaincy experiments are retained.

The read-only shot and armband readiness audit finds 568 buyable
players per retained GW13/GW14 market with prior usage and a single
upcoming fixture. None meets the six-round older-own threshold or
the combined requirement of two timely shot exposures and usable
positive usage history. The strict cutoff and calendar rejection have
focused regression coverage. A separate protocol defines exposure
eligibility, independent minutes, common-XI scoring and settlement
before any later authorization. It neither registers nor runs a trial.

Reproduce with `python -m research.tools.shot_armband_readiness`.
See `research/SHOT_ARMBAND_VALIDATION_PROTOCOL.md`.

The same-XI captain concentration check reproduced the fixed +63
bonus points on the 93 previously observed weeks. After excluding
each season's most nominated Recent Five captain from both armbands,
the older-own advantage was +50. When the omitted leader was chosen
only from prior reconstructed nominations, it was +72. Only six of the
original +63 points came from weeks where the season leader wore an
armband in either arm. Every season's block interval includes zero
under both exclusion variants. The result tests concentration on
observed cohorts without qualifying an independent promotion case.

Reproduce with `python -m research.tools.captain_concentration /tmp/fpl-event-sources /tmp/fpl-2022-component.csv`.

The scored deadline replan audit carries one common first decision
from GW13 to the fresh GW14 market. Immediate, three-club-match and
five-club-match free-transfer rules all made the same two trades.
They projected 89 points versus hold's 83.5 and realized 31 net
versus hold's 40, with no hits. This is a single observed second
deadline from the public hypothetical example. Missing checked
players preserve an unknown delta. The result does not distinguish
horizons or establish future replan value.

Reproduce with `python -m research.tools.scored_deadline_replans`.

### Season-specific event-to-points replay

The named-squad replay reconciles 2,797 archived player rows including
632 independently checked unused named substitutes. Three arms share
1,870 matched predictions, 251 of them confirmed nonappearances.
Total points MAE was 2.300 for the cohort trailing-five benchmark,
2.092 for the direct goal model and 2.086 for shot conversion. The
arms found 44/49/49 weekly top-20 returns of seven points or more.
On nonappearances, MAE rose from 1.404 to 1.973/1.970. The gain
therefore does not carry through to verified unavailable players.
No goalkeeper comparison qualified. The positional scoring weights
are for 2026/27 and the later bootstrap supplies archived roles.
The cohort is selected from checked named match squads, so this
compares conditional points only. Strict eligibility remains zero
and no independent or realized selection benefit is established.

Reproduce with `python -m research.tools.commentary_point_scores`.
The shot/armband source gate additionally rejects any apparent
single club fixture when a second assigned fixture has unknown kickoff.

The archive market representativeness audit compares the newly
scored named-roster subset with all 568 checked buyable players in
each of GW13 and GW14. The reconciled sample covers 198 and 258
players. Its nonappearance counts are 47/198 and 54/258, versus
214/370 and 206/310 outside the sample. Points means are 2.18/2.39
inside and 1.29/0.95 outside. The point study's named-roster results
cannot be transported to market rankings or ownership without a
separately verified roster eligibility and nonappearance forecast.

Reproduce with `python -m research.tools.named_roster_selection_audit`.
Next action: source a later independently timed registration and
appearance history sufficient to build the full eligible market vector
with explicit unsupported fallback, then use the existing sealed
comparison protocol on an authorized later target. The remaining
historical follow-up is to verify sufficient named-registration
coverage for nonappearance calibration outside the commentary subset.

The independent named-usage audit removes the requirement for
commentary counts to reconcile before an appearance or unused-bench
label can qualify. Across checked GW8–14 match sheets it reports
2,165 positive minutes, 630 explicit named unused substitutes,
one ambiguous zero-minute label, and five unbound or missing outcomes.
Both historical markets had the same 1,600 already received prior
labels (1,246 positive and 354 unused). They supply conditional
usage history. As-of market registration outside named match squads,
and timely shot exposure, remain separate missing requirements.

Reproduce with `python -m research.tools.named_registration_readiness`.
The next offline task is to compare an explicit two-stage probability
of nomination and appearance against the market-usage baseline.
Only admit nomination negatives with dated player registration, a
known fixture and a complete verified match sheet; otherwise keep
the champion fallback. Prospective shot or older-captain tests still
require a later authorized origin and checked settlement.

### 13 December GW15 evidence and manager persistence

Read-only hosted verification at 12:24 IST found zero runs of
manual workflow 438669272 and no GW15 entry in the untruncated
evidence ledger or published artifacts. The locked deadline was
12 December 19:00 IST. The hosted window was missed, and official
FPL still marked GW15 unfinished and unchecked at the observation.
There is no qualifying frozen pair to settle. The retained audit
records the official response digest, observed workflow inventory
and evidence ledger revision. No capture, dispatch or forecast ran.

The new manager/formation persistence audit used 180 club sides
with complete historical lookback. Following the latest XI,
latest same-venue XI and three-match frequency yielded respectively
8.861, 8.422 and 8.672 correct starters on average. Three-match
modal formation hit 156 shapes versus 149 for latest formation.
Only 20 GW13 sides had eligible predictor receipts. None had a
known manager switch, so there is no evidence of a manager-regime
effect within that gated subset. Reproduce with
`python -m research.tools.manager_lineup_persistence`.

### Unconditional market replay

The research-only nomination hurdle requires dated registration, a
complete fixture sheet and an earlier checked receipt. Zero rows met
that full training contract at the two retained origins. The fallback
estimates starting, appearance and minutes directly from earlier
market-usage labels. It weights past appearance points once, retains
verified nonappearance cards and falls back to Recent Five where form
is unsupported. The direct-goal arm replaces the historical goal
contribution only with linked prior scoring evidence. The shot arm
has no qualifying predeadline joint evidence and therefore matches
availability form. No postdeadline target nomination or minutes enter
any decision.

All arms scored 568 checked buyable players each week, including
261/260 nonappearances. The 77 official unavailability masks per
week count as expected zero only for market error measurement; they
remain unavailable for selection. Starts Brier was 0.140/0.136,
appearance Brier 0.129/0.132 and minutes MAE 23.31/23.02.
Recent Five, form, direct goals and official points market MAE were
1.274/1.202/1.196/1.350 in GW13 and 1.408/1.306/1.278/1.342 in GW14.

Carried net points were 87/87/75/84 respectively. In GW14 the
direct-goal arm identified one more 7+ scorer and scored 44 in a
fresh legal £100m draft versus Recent Five's 40. Its carried squad
scored 26 versus 38, with one captain point versus six. Better
forecast error did not produce better carried decisions. Hold from
the champion state scored 49/44. No promotion.

Reproduce with `python -m research.tools.market_availability`.

The market nomination evidence audit binds exact checked fixture
outcomes to named starting XIs and nine-person benches with
effective predeadline buyable membership. It verifies 378/396
nominations and 165/172 omissions at GW13/GW14 respectively.
One side was incomplete and excluded. The checked usage and
lineup receipts arrived after the original deadlines, including
the next market's deadline, so prior nomination fit support
remains zero. Reproduce with
`python -m research.tools.market_nomination_readiness`.

The GW14 common-state attribution places the direct-goal arm's
12-point loss versus Recent Five entirely in the post-transfer
squad, with zero additional XI, bench or armband policy effect
under the ordered crossover. This explains why the raw five-point
captain gap does not isolate captain selection. The official
provider arm started GW14 with different ownership after GW13,
so a same-state causal comparison is withheld for that arm.

The opponent-shape continuation compared a club's latest formation
with its previous shape against opponents anticipated to use the
same formation, within the last observed manager's matches.
On 180 reconstructed sides, latest and matchup-conditioned shape
were correct 149/156 times. The 126 matchup-supported sides gained
5.56 percentage points. No side retained two prior comparable
matchups under original receipt cutoffs, so both policies made
identical predictions on the 40 receipt-gated sides (33 correct).
This is retrospective tactical coverage, not FPL match-up value.
Reproduce with `python -m research.tools.opponent_formation_readiness`.

Next continuation is to join later checked nomination labels only
after securing earlier registered targets with genuinely timely
receipts, then run the joint availability and shot comparison on
an authorized unreserved origin. In parallel, retain predeadline
manager reports and formation information to create fresh
receipt-gated opposition profiles. The missed GW15 freeze cannot
be recovered from later outcome data.

The unconditional comparison also accepts explicit offline origin
triples using repeated `--origin ARCHIVE SHA256 CHECKED` arguments.
The explicit historical pair reproduces the default artifact byte
for byte. This path reads existing deadline and settlement files;
it neither captures nor seals forecasts. The next decision study
can use this command once another eligible archived market and its
officially checked results exist. Independent nomination/shot
promotion still requires timely registered histories and a new
authorized sealed comparison.

### Points-first priorities and GW16 preparation

The updated standing mandate allocates 70/15/10/5 to immediate
prediction and legal decision value, football intelligence, rolling
transfer value and essential engineering. The current official
source-only receipt identifies GW16 at 16:30 IST on 19 December.
The reserved role-window window opens at 10:30 IST that day.
The existing role-window planner refused the prepared config outside
the window before any forecast output or capture. No hosted role-window
dispatch or scheduling authorization is on record. Runner and timestamp
access and specific-origin permission remain owner-dependent, as does
the verified private squad snapshot for actual-ownership scoring.

The raw public receipt and preview are retained locally under
`/workspace/scratch/fpl-gw16-readiness`. The official GW15 displayed
average was 52, with both finished and data_checked false. The owner's
displayed 47 remains provisional. No GW15 forecast or competition
outcome was reconstructed. Reproduce readiness with
`python -m research.tools.weekly_origin_readiness BOOTSTRAP SHA256 RECEIVED_AT`
and consult `ops/next-origin-readiness.md` for the authorized workflow.

### Selection loss, ranking and transfer opportunity cost

Using only earlier seasons to choose the older-form weight, the
aggregate MAE, aggregate squared and fixed champion-XI/captain
weighted squared objectives chose 0.20, 0.375 and 0.60 in each
later season. On the same redrawn hypothetical squads over 70
observed weeks they gained +7/+33/+67 net versus Recent Five.
Selection-weighted season totals were -12/+62/+17. Its exact
crossover attributes +50 to armband changes on the unchanged XI,
+27 to lineup and bench under the old armbands and -10 to their
interaction. Only one season's paired interval excluded zero.
The history sources have no verified original publication times
or ownership and do not establish promotion.

On GW14's common rank-eligible cohort the availability/direct
forecast improved MAE from 1.589 to 1.438 but worsened MAE on actual
7+ scorers from 6.306 to 7.010. The direct model signed defenders
ranked third and fourth in its predictions who finished 40th and
39th, both scoring two points. It sold a defender ranked 22nd in
the forecast who finished fourth and scored ten. Its trade bundle
projected +2.81 raw player points and realized -9; Recent Five
projected +10.25 and realized -2. The different signings and sales
therefore cost seven raw points before actual lineup and armband
effects. The settled carried loss was 12 versus Recent Five and 18
versus hold. FPL defensive ranks use a common archive pool with
a fixed identifier tie-break. The checked GW14 £100m ceiling
was 157 in that cohort, with regret 117/113/110 for Recent Five,
availability/direct and the official field. An exact same-squad
lineup oracle showed 3/8/7 regret respectively. Hindsight was
computed only after checked settlement.

Reproduce with `python -m research.tools.market_availability --decision-diagnostics`
and `python -m research.tools.form_objective_replay /tmp/fpl-event-sources /tmp/fpl-2022-component.csv`.

The GW16 source-only fixture receipt verifies ten single fixtures
and no unknown kickoff. The preview now rejects blank, double,
duplicate or stale calendars. Reconfirm near the authorized window
with the retained fixture digest and `--fixtures BODY SHA256 RECEIVED_AT`.

The same selection-weighted fit by position gained +73 versus
Recent Five compared with the global weight's +67. The entire
six-point difference was in 2023/24, when the position fit used
an older-form weight of 1.0 for forwards while other positions
used 0.6. All later position weights equal 0.6. This sensitivity
does not establish a distinct positional improvement.

The checked weekly reporting rehearsal admitted 491 per-player
errors per forecast policy and the official GW14 average of 48.
Hypothetical Recent Five hold projected 83.5 and realized 40;
the free transfer arm projected 87 and realized 25, or -15 versus
hold. This is a distinct existing GW14 resource example from the
common carried path. The scorer now exposes official average only
after checked settlement, signed errors, frozen-to-realized net
gaps, armband and autosub contributions, and net versus hold.
Reproduce with `python -m research.tools.weekly_settlement_rehearsal`.

Next runnable task after acquiring a fresh eligible checked market:
admit complete receipt-timed usage, compare the fixed selection-
weighted forecaster against Recent Five and official FPL on one
common squad and separately fix XI while comparing captaincy.
Do not repeat tuning on the observed historical cohorts. Prepare
the reserved role-window pair at the verified opening time only
after specific owner authorization. Keep private actual ownership
separate and record any missed capture as a miss.

### Authorized GW16 execution preparation

The owner explicitly authorized the public hypothetical role-window
comparison against Recent Five on 19 December 2026 from 10:30 to
16:30 IST, conditional on runner and timestamp destination readiness.
The exact origin, engine revision, repositories and scope are retained
in `experiments/protocols/gw16-owner-authorization.json`. The new
sandbox workflow uses a push-triggered credential/runner check only;
its independent scheduled capture attempts begin at 10:30 IST, with
recoverable retry opportunities. It aborts forecasts outside the
specified UTC window and reserves the final 30 minutes for evidence
publication. The GW15 workflow and frozen files remain untouched.

The archived full-pool role-window rehearsal used 675 players and
completed planning, sealing, and archive replay in about a second
locally, with network reads replaced by pinned archived bytes.
The current-clock GW16 wrapper refused capture outside the window.
No real GW16 forecast was generated by either check.
