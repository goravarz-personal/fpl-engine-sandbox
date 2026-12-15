# Fixed-cohort sealed forecast review

Use this offline after the separately authorized capture and settlement of
every registered origin. Publish a registration artifact containing exactly
`plan.json` with `season`, `revision`, `expected_weeks`,
`baseline_decision` and `challenger_decisions`. Preserve the authenticated
provider metadata and artifact bytes. Registration must be independently
observed before the first deadline. Retained timestamp evidence must come
through the existing trusted provider workflow. A synthetic response only
exercises the verifier.

After all checked outcomes arrive, prepare a collection manifest containing
the five registered fields, plus:

- `registration` with `delivery`, `delivery_sha256`, `provider_response`,
  `provider_sha256` and `identity`.
- `origins` in the exact registered chronological order. Each row includes
  `week`, `packet`, `packet_sha256`, `delivery`, `delivery_sha256`,
  `provider_response`, `provider_sha256`, `checked`, `checked_sha256`
  and `identity`. An identity contains `repository` (numeric repository
  ID), `run` (workflow run ID) and `artifact_name`.

Paths are relative to the collection manifest. Execute:

```sh
python -m research.tools.sealed_origin_batch manifest.json TRUSTED_MANIFEST_SHA256
```

Each packet independently passes the existing provider, market, lineup and
checked outcome gates. An incomplete arm leaves complete-cohort totals
unknown. Per-round metrics and paired decisions remain available. Adding
scores across sealed origins alone does not establish continuous ownership.

For offline rehearsal, use the same command with `--rehearsal`, omit the
registration and postdeadline fields, and supply only schema 2 rehearsal
packets. This mode produces structural qualification only. The retained
GW14 rehearsal qualified 675 players and 28 candidate decisions without
scoring any outcomes or registering a trial. Build the archived GW14 packet
at revision `743a6ad735e8b7116ce7ca96f9cc01b22435f521` with
`python -m research.tools.full_forecast_packet`, the public hypothetical GW14
resources and the official 2026/27 rules. Then set the manifest arms to
`recent_five_hold` and `outfield_hold`, season `2026-27`, expected week
`[14]`, and the generated packet digest. The report is stored at
`experiments/diagnostics/gw14-sealed-origin-batch-rehearsal.json`.
