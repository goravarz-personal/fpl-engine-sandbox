# Owner runbook for the locked GW15 pair

The fixed window is **12 December 2026, 13:00–19:00 IST**
(**07:30 UTC inclusive, 13:30 UTC exclusive**). The original
protocol, rules and forecast code come from Git revision
`661eaa9e5f5a5f412a868a6b78c7b9e3cd553ea7`. Python is 3.12.14
and the original requirements file pins ten dependencies.
The launcher compares installed versions before capture. In the
window it accepts the public official next-event bootstrap, full
assigned fixtures, and checked earlier event labels. It needs
no FPL account credentials. The hosted publication credential is
only for the evidence repository.

## Install and dispatch after owner approval

The dedicated workflow is staged as an example. Authorize its
installation on sandbox main and nominate the operator who will
dispatch it. Use the reviewed development commit containing this
runbook as `ENGINE_REV`.

```sh
git clone https://github.com/goravarz-personal/fpl-engine-sandbox.git
cd fpl-engine-sandbox
git fetch https://github.com/goravarz-personal/fpl-selection-engine.git dev/fpl-engine-phase2
git merge-base --is-ancestor 661eaa9 HEAD
git show "$ENGINE_REV:ops/gw15_manual.py" > ops/gw15_manual.py
git show "$ENGINE_REV:ops/gw15-manual.workflow.example.yml" > .github/workflows/gw15-manual.yml
git add ops/gw15_manual.py .github/workflows/gw15-manual.yml
git commit -m 'Stage manual-only locked GW15 capture'
git push origin HEAD:main
```

Confirm the existing `fpl-evidence-publication` environment, its
publisher credential, and the evidence branch's deletion and force
push restrictions. Confirm the current official deadline and next
event before dispatch. A change to either makes this locked protocol
ineligible. Record the mismatch and retain the original times.
Any replacement origin needs separate owner approval and protocol.

Early in the authorized window, run:

```sh
gh workflow run gw15-manual.yml -R goravarz-personal/fpl-engine-sandbox --ref main
gh run list -R goravarz-personal/fpl-engine-sandbox --workflow gw15-manual.yml --limit 3
gh run watch RUN_ID -R goravarz-personal/fpl-engine-sandbox --exit-status
```

The manual fallback is **Actions → Locked GW15 manual capture → Run
workflow → main** in the sandbox UI. This uses the same guard and server
timestamp path. Check the prepare step for `ready_to_anchor`.
An `already_retained` result verifies the existing seal and independent
receipt without making new predictions. Dispatch near the opening to leave time for optimization and upload.
An `outside_window` result
makes no pair. After `missed_window`, record the miss with its run ID.

## Verify and retain

Read the successful run ID, attempt, GitHub artifact ID and ledger SHA.
The provider artifact must contain the exact sealed pair and capture
receipts. The provider's artifact creation time and the authenticated
metadata response Date must both precede 13:30 UTC and follow the
two local freezes. The append can finish after the deadline if these
original dates qualify. A job's success badge alone is insufficient.

```sh
git clone -b main https://github.com/goravarz-personal/fpl-engine-evidence.git gw15-ledger
PYTHONPATH=. python ops/gw15_manual.py verify-published gw15-ledger
git -C gw15-ledger rev-parse HEAD
git -C gw15-ledger bundle create "$PWD/gw15-evidence.bundle" main
sha256sum gw15-evidence.bundle > gw15-evidence.bundle.sha256
```

Retain the bundle and checksum on separate owner-controlled storage.
Verify from that copy without contacting the Actions artifact API:

```sh
sha256sum -c gw15-evidence.bundle.sha256
git clone -b main gw15-evidence.bundle gw15-recovered
PYTHONPATH=. python ops/gw15_manual.py verify-published gw15-recovered
```

The branch carries the provider response, outer ZIP and all sealed
bytes. Artifact expiry does not affect a verified checkout or bundle.
Before expiry verify one restored copy and record its location and
checksum privately. The protected branch alone is one storage location.

## Failure recovery

- If the dispatch never starts or fails before capturing evidence, retry
  manually while the official and locked windows still agree.
- If verified anchoring succeeded and ledger publication failed, keep
  the original recovery artifact. Download **gw15-verified-recovery-RUN_ID-ATTEMPT**
  and verify it against its saved receipt before an approved append.
  Never create a replacement timestamp.

  ```sh
  gh run download RUN_ID -R goravarz-personal/fpl-engine-sandbox -n gw15-verified-recovery-RUN_ID-ATTEMPT -D gw15-retry
  PYTHONPATH=. python ops/gw15_manual.py verify-published gw15-retry
  git -C gw15-ledger pull --ff-only
  PYTHONPATH=. python ops/evidence_packet.py append gw15-retry gw15-ledger
  git -C gw15-ledger add --all
  git -C gw15-ledger diff --cached --quiet --diff-filter=CDMRTUXB
  git -C gw15-ledger commit -m 'Recover independently timestamped GW15 evidence'
  git -C gw15-ledger push origin HEAD:main
  ```

  If the staged diff is empty, the existing evidence already matches.
  If append reports conflicting bytes or the push rejects, stop and
  verify the latest ledger. Preserve both archives for review and
  never force push.
- If there is no qualifying provider receipt, retry within the window
  or mark the trial missed. A local guarded invocation can help diagnose
  infrastructure, but a local clock cannot qualify independent
  evidence. After cutoff, no replacement capture or timestamp is valid.

The offline rehearsal uses retained GW14 source bytes, restricted to the trial squad, with an explicitly
synthetic clock and next-event selection. The initial full-pool rehearsal exceeded a 100-second local test
cap, so end-to-end full-pool latency within the 25-minute hosted
job limit remains unverified. It exercises the exact pinned
planner in temporary storage. The earlier public acceptance ledger
was recovered from a standalone bundle without using Actions artifacts.
Neither exercise is a prospective GW15 result.
