# FPL Selection Engine

For private next-Gameweek advice with the stable champion, use the [on-demand command](ops/ON_DEMAND.md). The [master charter](CHARTER.md) defines the development and promotion criteria.

## Development

Use the Python version in `.python-version`.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Reproduce the archived experiments

Run these commands from the checkout root. Use a new output directory for each
replay. Commands should stop on failure.

```sh
set -e
mkdir -p artifacts/migration
cd artifacts/migration
cat ../../FPL_migration_bundle.zip.part00 ../../FPL_migration_bundle.zip.part01 ../../FPL_migration_bundle.zip.part02 > FPL_migration_bundle.zip
unzip -t FPL_migration_bundle.zip
unzip -n FPL_migration_bundle.zip -d legacy
cd ../..
python -m fpl_engine.inventory artifacts/migration/FPL_migration_bundle.zip > artifacts/migration/inventory.json
python -m fpl_engine.deadline_audit artifacts/migration/legacy/FPL-Core-Insights-main.zip > artifacts/migration/deadline-audit.json
python -m fpl_engine.reproduce artifacts/migration/legacy artifacts/migration/reproduction
```

The replay writes fresh CSVs, logs, pinned runtime versions, metrics and a
SHA-256 comparison. It exits with a failure if a delivered CSV differs.
See the [checkpoint](PROGRESS.md) for the deadline audit findings and the
scope of the forecasting and transfer-planning modules.

## Phase 2 interfaces

- `fpl_engine.snapshots.load_deadline` admits digest-bound player, schedule and
  result snapshots. Verify source availability independently before use.
- `fpl_engine.evaluation.compare_horizons` compares 1-, 3-, 5-, 6- and
  8-gameweek policies. Supply finalized appearance labels for scoring and
  verified chip rules to enable chip options.
- `fpl_engine.models` fits position-specific estimators from labeled events
  available at the decision cutoff. For optional LightGBM and CatBoost smoke
  tests, install `requirements-models.txt` and run
  `python -m unittest discover -s tests -p test_models.py -v`.
- `fpl_engine.weekly` can write a no-overwrite predeadline recommendation
  and audit its score. Retain the returned digest independently. These
  functions use the local UTC clock and need authenticated storage and a
  scheduler for operational use.

### Prospective ingestion and monitoring

`fpl_engine.live.freeze_live_plan` expects a trusted HTTPS provider with
read-only bearer access to `/{season}/{gameweek}/players.json`,
`fixtures.json` and `history.json` under a configured base URL. The
normalized payloads follow `fpl_engine.snapshots.load_deadline`. Inject the
credential through your runtime secret store. Set `capture_directory` to
keep raw response bytes and first-receipt metadata. Retain the recommendation
digest independently, since local filesystem timestamps and files can be edited.

After the source confirms outcomes are final, supply their publication times,
the stored digests and finalized points/appearances to
`fpl_engine.monitoring.performance_report`. The result includes net points,
MAE and the number of weeks scored. The prospective estimate uses projected
XI and chip points; autosubs and vice fallback enter the finalized score.

The operational entry points are:

```sh
python -m fpl_engine plan deadline.json recommendation.json captures
python -m fpl_engine report audit.json
```

Inject `FPL_FEED_TOKEN` through the runtime secret store before running
`plan`. The deadline config contains `feed_url`, `season`, `week`,
`deadline` (ISO 8601 with offset), `model_revision`, `horizon`, and
`squad` with `purchase_prices` (player ID and price in tenths pairs),
`bank_tenths`, and `free_transfers`. Supply `rules` with a verified
`source`, `final_week`, `free_transfer_cap`, `hit_cost`, and `chips`
with `preserve_saved_transfers`, optional `free_hit_min_gap` and
`allowances` rows (`chip`, `first_week`, `last_week`, optional
`count`). The optional `played_chips` list contains week and chip pairs.

The audit manifest contains a `weeks` list. Each row gives a
`recommendation` path, `recommendation_sha256`, `outcomes` path and
`outcomes_sha256`. Paths are relative to the manifest unless absolute.
Outcome files contain `season`, `week`, `finalized_at` and `players`
with player ID, position, points and appearance. Retain both digests in a
trusted store, and obtain finalized labels from an independent source.

To use the public FPL API directly, set `"provider": "official"` in
the deadline config instead of supplying `feed_url` or a token. The
runner uses unauthenticated HTTPS GET and retains raw API responses
alongside normalized captures. Set `history_weeks` to a value from 1
through 8 to change the recent result window. The execution environment
must allow `fantasy.premierleague.com`. Unassigned fixture dates fail
closed, because a projected blank cannot be verified in that case.

After the official event is finished and checked, collect its finalized
read-only results and preserve the returned digest independently:

```sh
python -m fpl_engine collect-outcomes recommendation.json RECOMMENDATION_SHA256 captures/players.json finalized
```

This writes the official source responses and receipt metadata alongside
`finalized/outcomes.json`. It uses the deadline capture's player positions.
Add the output paths and digests to the audit manifest and run `report`.

For opt-in periodic settlement on a persistent runner, review
`ops/settlement.cron.example`. The underlying command is safe to repeat:

```sh
python -m fpl_engine settle-archive experiments/prospective/2026-27-gw13 artifacts/settlements
```

A successful finalized run writes a separate digest-addressed settlement
with official receipts. Store the completion and its digest independently
using timestamped storage. Pending runs do not write a settlement.

For a real manager's advisory plan, provide `squad_file` pointing to a
local JSON file containing `purchase_prices`, `bank_tenths`,
`free_transfers` and `played_chips`. Supply an empty chip list explicitly
when no chips have been used. The engine does not infer these fields from
public picks or ask for account access. Keep private squad files outside
the repository.

For a hypothetical trial, replace the squad with
`"draft_budget_tenths": 1000`. With `--benchmark benchmark.json`, the plan
command freezes both the projected-points draft and a cheapest-legal
hold squad from one capture. The benchmark makes no transfers or chip
plays. Supply `"rules_file": "/path/to/configs/official-2026-27.json"`
to use the source-backed 2026/27 profile. The public adapter checks its
chip windows and transfer cap against the live bootstrap.

Package newly frozen plans using the digests retained independently at
freeze time. The source directory contains `recommendation.json`,
`benchmark.json`, and `captures/`. The packaging step can occur after
the deadline. It verifies the earlier freeze and does not replace it.

```sh
python -m fpl_engine seal-archive PLAN_DIR NEW_ARCHIVE RECOMMENDATION_SHA256 --benchmark-digest BENCHMARK_SHA256
```

Use `--paired` to settle an archived recommendation and benchmark against
matching finalized event receipts. To replay their uncertainty simulation
from frozen inputs, without accessing live outcomes:

```sh
python -m fpl_engine settle-archive experiments/prospective/2026-27-gw14 artifacts/settlements --paired
python -m fpl_engine simulate-archive experiments/prospective/2026-27-gw14 --draws 1000 --seed 42
```

After a settlement has been published, export the matching model rows:

```sh
python -m fpl_engine export-event-rows experiments/prospective/2026-27-gw13 artifacts/settlements
```

Save the exported JSON and independently retain its SHA-256. To compare
models, create a manifest with an `exports` list of `path` and `sha256`
pairs. An optional `ablation_groups` map names feature groups to remove.
Each value is a list of feature names from the export. Use
`python -m fpl_engine evaluate-events --help` for cutoff and model options.
Keep holdout dates fixed before inspecting their outcomes.

Set `benchmark_policy` to `matched_lag` in a paired plan to compare an
unshrunk lagged-points forecast against the candidate with identical
starting resources, horizon and chip allowances. Set `prior_fixtures`
explicitly to predeclare the candidate's shrinkage weight. The default
`matched_hold` benchmark shares the resources and can use the scoring
chips while holding transfers at zero. Older frozen policy files remain
scoreable.

For a diagnostic season projection, run
`python -m fpl_engine.season_preview experiments/prospective/2026-27-gw14 configs/official-2026-27.json --horizon 1 --prior 3`.
Prices, fixture assignments and forecast rates remain fixed at the
capture. The output separates projected gross points, hits and net.

For an opt-in short-horizon prospective trial, add `"club_games": 3`
or `5` and `"free_only": true` to the plan config. The immediate GW
retains every scheduled fixture; decay applies to later club games.
A matched-lag benchmark uses the same resources and free-transfer
constraint. The default live policy remains unchanged without these
settings.
