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
