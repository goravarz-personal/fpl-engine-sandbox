# First hosted acceptance checkpoint

The sandbox import is prepared locally at
`4db4986518a3c2abcf4ea9cbefbad004953ec381` in
`/workspace/fpl-engine-sandbox-acceptance`. Its two parents preserve the
initial sandbox README and reviewed engine revision 8371fc5. The
original GW15 Git object 661eaa9 is reachable and the original
protocols, frozen artifacts and pinned launcher match the engine
checkout byte-for-byte. The staged sandbox has one active workflow
definition, with manual dispatch as its sole trigger and no trial
or forecast option. The development branch carries an inactive copy
for recovery.

| Item | Observed result |
| --- | --- |
| Sandbox `main` before import | `5deea36024319566d9cdf5d86529a6bc81993397` |
| Evidence `main` before acceptance | `1e4cdea42a84872194545077a0834259ee06f4d7` |
| Evidence protection | Active ruleset 28582233 with deletion and non-fast-forward restrictions |
| Sandbox environment | `fpl-evidence-publication` exists and reports no protection rules |
| Workflow configuration | Fixed `goravarz-personal/fpl-engine-evidence/main` destination. One secret reference, `FPL_EVIDENCE_TOKEN`. Workflow token has Contents read and Actions read. |
| Credential metadata | Connector returned HTTP 403 for repository Actions permissions and environment variable/secret listing. The publisher credential's presence and scope are unverified. No values were read. |
| Sandbox import | Git push returned HTTP 403 for `goravarz-personal`. Cloud runtime confirmed the Codex installation excludes the sandbox. |
| Hosted acceptance run IDs and runner minutes | None. No manual acceptance was dispatched and runner usage is unmeasured. |

After connector access is granted, push the prepared commit with a
normal fast-forward from the sandbox checkout. If the sandbox main
has advanced, fetch and integrate it without overwriting owner work.

The owner should verify the `fpl-evidence-publication` environment
contains a publisher credential with Contents write for the evidence
repository. Confirm the approved manual runner usage and any required
environment review. Dispatch `manual-acceptance.yml` on sandbox main
with `publish=false` to verify pinned history, credential access and
evidence rules without writing evidence. After that passes, dispatch
the same workflow with `publish=true`. It collects only public
bootstrap and fixture responses and retains their digest and receipt
times. It verifies GitHub's outer artifact, publishes append-only,
checks idempotent re-append, attempts a harmless non-force stale
writer, and verifies recovery from a fresh clone of the public ledger.
The workflow never invokes the planner.

Capture actual run IDs, job start and end times and durations,
provider artifact ID and dates, public source digests, accepted ledger
SHA and recovery verdict in this report after the hosted run. Local
checks establish workflow and evidence format behavior only.
