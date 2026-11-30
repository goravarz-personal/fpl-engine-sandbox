# FPL Selection Engine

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
