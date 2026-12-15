# First hosted sandbox acceptance

The public-data sandbox acceptance completed on 2 December 2026.
The sandbox import `4db4986518a3c2abcf4ea9cbefbad004953ec381`
preserved both repository histories. The tested sandbox tip is
`cf30e04f17c148893fe76c14fb4eb043b700e0c1`. The sandbox retains
`661eaa9e5f5a5f412a868a6b78c7b9e3cd553ea7` as an ancestor.
The original GW15 protocol, locked launcher and frozen archives
match the reviewed development checkpoint byte-for-byte.

The only installed workflow is manual dispatch with a boolean
publication option. It collects only the public FPL bootstrap and
fixture endpoints. It never calls the planner. Its destination is
fixed to `goravarz-personal/fpl-engine-evidence/main`, which requires
no destination repository variables. The sandbox environment is
`fpl-evidence-publication`. Direct secret and variable metadata
listing returned HTTP 403 to the connector. The hosted preflight
verified an injected credential with push permission and the full
run proved the credential could append. No secret values were read
or printed. Evidence branch ruleset 28582233 blocks deletions and
non-fast-forward updates.

| Hosted run | Result | Job runtime | GitHub workflow duration | Billed runner minutes |
| --- | --- | ---: | ---: | ---: |
| [46934651421](https://github.com/goravarz-personal/fpl-engine-sandbox/actions/runs/46934651421) | Credential and rules preflight passed | 8 s | 15 s | 0 |
| [46934682076](https://github.com/goravarz-personal/fpl-engine-sandbox/actions/runs/46934682076) | Publication succeeded. Stale-writer rehearsal failed after publication. | 36 s | 42 s | 0 |
| [46934738431](https://github.com/goravarz-personal/fpl-engine-sandbox/actions/runs/46934738431) | Full acceptance passed | 37 s | 42 s | 0 |

GitHub job start and end timestamps give 81 seconds of combined job
runtime (1.35 runner-minutes). Its run usage endpoint gave 99 seconds
of workflow duration and zero billed Ubuntu milliseconds across all
three runs. The first publish run omitted the tree argument to
`git commit-tree`. The corrected sandbox revision supplies the
tree explicitly and only accepts a non-fast-forward or fetch-first
rejection as proof of the stale writer check.

## Independent verification

All times below are UTC on 2 December 2026. The successful run
collected the bootstrap at 17:50:18.234613 and fixtures at
17:50:18.286327. GitHub artifact `15635487938` was created at
17:50:19 and its metadata HTTP Date was 17:50:20. Its outer SHA-256
is `2963e446f66967c49186f35d02b75bd266d132f5ff45563d30e29afe135fa88c`.
The inner packet SHA-256 is
`b590754932a41f9e29b1894e7ce144a6d7347acdf638aa5acdf7b40065a0fb19`.

The first publication is retained at
`8958507c26aa8ea67487202374338662131943ee`, with artifact
`15636824443`, created at 17:49:23 and observed at 17:49:24.
The corrected run appended
`a1dd65ff5564d85bd279ba8a5ab7495e6fada81d`. The two commits
added 12 paths and changed or deleted none of the existing bytes.
The hosted run re-appended the same packet with a clean status,
rejected a stale non-force writer, and recovered from a fresh public
clone. A separate fresh clone verified both saved metadata receipts,
outer ZIPs, inner packets and every source digest.

```sh
PYTHONPATH=. python ops/evidence_packet.py verify-recovery LEDGER 46934738431 1 1480978469
```

This acceptance covers public receipt collection and protected evidence
transport. No prospective forecast, real transfer, chip, automatic
trigger or production service was used. PR #2 remains open and draft.
