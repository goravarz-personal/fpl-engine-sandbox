# fpl-selection-engine
## Development

Use the version in `.python-version`. The migration inventory currently uses
the standard library.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Once the migration archive is available, record its original bytes and member
hashes before importing any files. Keep local experiment artifacts under
`artifacts/`.

```sh
mkdir -p artifacts
python -m fpl_engine.inventory /path/to/FPL_migration_bundle.zip > artifacts/migration-inventory.json.tmp &&
  mv artifacts/migration-inventory.json.tmp artifacts/migration-inventory.json
```

See [PROGRESS.md](PROGRESS.md) for the migration checkpoint.
