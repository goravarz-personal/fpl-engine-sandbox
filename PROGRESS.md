# Progress

Base commit is `fec29e9` on GitHub `main`. Development branch is
`dev/fpl-migration-audit`.

The first roadmap item is blocked on `FPL_migration_bundle.zip`. The archive
was unavailable in the task and workspace at the time of this checkpoint.
The roadmap still has all items open. The tooling in this branch produces
a byte-level inventory of a ZIP and its file members without extracting or
executing any member. The archive itself has yet to be inspected.

## Verification

Python 3.12.14 installed the standard-library-only requirements file and ran
`python -m unittest discover -s tests -v`. Two tests passed. Temporary ZIP
fixtures exercised content hashes, duplicate entries, and rejection of invalid
archives. GitHub Actions execution remains unverified.

No historical forecasts, legacy results, model comparisons, or live
predictions have been validated. There are no measured points or model
rankings to report.

## Resume here

1. Obtain the original ZIP and run the inventory command in the README.
   Retain the original bytes and generated member manifest for provenance.
2. Review paths and member types before extracting to a staging directory.
   Inspect scripts, data units and timestamps, dependency declarations, and
   any supplied results. Preserve the original files. Refactor machine-specific
   paths using explicit configuration and pin dependencies after inspection.
3. Reproduce each documented run with recorded inputs, commands, versions,
   seeds, and outputs. Compare independently generated metrics against the
   legacy reports and record discrepancies. Treat historical legacy outputs as
   reproduction evidence only until the leakage audit establishes whether their
   inputs were available at each deadline.
4. Run the deadline audit against original snapshots and source metadata.
   Verify feature and prediction timestamps, eligible players, point-in-time
   prices and fixture versions, and train/test separation. Record source gaps
   and exclude unverifiable inputs from historical forecasts.
5. Continue in ROADMAP.md order and check off items only with executable
   evidence. Freeze predeadline predictions for prospective validation.
