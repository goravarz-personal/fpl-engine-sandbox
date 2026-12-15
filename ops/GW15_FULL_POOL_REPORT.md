# Hosted timing for the locked planner

[Run 46937420054](https://github.com/goravarz-personal/fpl-engine-sandbox/actions/runs/46937420054)
passed on sandbox revision `2cfe5b8`. Job `143662600886`
ran for 158 seconds, from 18:15:12 to 18:17:50 UTC on 2 December
2026. GitHub reports 200 seconds of workflow duration and zero
billed Ubuntu milliseconds. The 25-minute job limit left 22 minutes
22 seconds of margin in the measured case.

This was a **synthetic offline-clock GW14 rehearsal**, with all 675
players from archive SHA-256
`7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c`.
It used the pinned `661eaa9` implementation, original Python and package
pins, and the same rules and squad settings. The temporary configuration
used GW14's archived deadline, and a simulated predeadline clock.
No forecast for the reserved GW15 origin was created.

| Phase | Observed duration |
| --- | ---: |
| Checkout of code/archive history | 2 s |
| Archived input extraction and SHA-256 check | Same second in GitHub job metadata |
| Archived endpoint reads inside the planning step | 0.007311 s |
| Planning and freeze, including input normalization | 120.319877 s |
| Sealing | 0.064095 s |
| Whole plan, seal and pack step | 123 s |
| Upload artifact | 2 s |
| Independent timestamp, digest and recovery verification | 3 s |
| Protected ledger publication and recovery from fresh clone | 4 s |
| Full runner job | 158 s |

GitHub step elapsed values have one-second resolution. The runner
measured planning and sealing with a monotonic clock. The input
phase accesses archived bytes. Live FPL response time and solver
latency on the actual GW15 input are still unknown.

Artifact `15638195159` was created at 18:17:39 UTC, and its
authenticated metadata HTTP Date was 18:17:40 UTC. Its outer SHA-256
is `4ef6ee4149d96c088ca3b22bf08e1e65dc9f142e6992388dc4f8c412f94bd00d`
and its inner packet SHA-256 is
`d1390fb72d424076491c032b676b252b484b6dba69b4e2fcb9f7bcc5039f0fba`.
The nine new paths at ledger commit
`a0bd73e6a0882539be9c95ef5f28b33d436f7d92` are entirely in
`rehearsals/46937420054-GW14-SYNTHETIC` and its attestation files.
No existing byte was modified or deleted and `trials/gw15` did not
exist. The actual cloud provider dates qualify the rehearsal packet's
transport only.

## Bottleneck and a possible future revision

Local full-pool stack samples at 60 and 120 seconds reached SciPy/HiGHS
in the transfer and lineup tie-breaking solves. The first was called
during the candidate's multiweek beam search and the second during
the benchmark chip comparison. On the hosted run the complete planning
step dominated runtime, while sealing and publication were much
shorter. An independent reduced-pool instrumentation run counted
258 optimizer calls and 123 distinct keys after including player
records, forecast slices, state, horizon and optimizer settings.

For a future independently approved revision, instrument every solver
phase and test an exact per-run cache of equivalent solver requests.
The cache key must include all inputs and objective settings, and
validation must compare both policy outputs, transfer paths and chip
decisions on archived full pools before use. Investigate a numerically
stable lexicographic tie-break only after checking exact-equivalence
conditions. Any pruning, relaxed optimality or beam-width change
requires separate predictive validation. The locked revision and
the trial remain unchanged.

## Recover independently

The evidence bundle for `a0bd73e` was cloned and its provider
receipt and all packet bytes verified without Actions artifact
downloads. The prepared filename is
`fpl-evidence-a0bd73e-recovery.bundle` with SHA-256
`10a2fa1e2621076bb4fc2be5c0dfa13cbd950f539ce07007880736764eb494f5`.

```sh
sha256sum -c fpl-evidence-a0bd73e-recovery.bundle.sha256
git clone -b main fpl-evidence-a0bd73e-recovery.bundle rehearsal-ledger
PYTHONPATH=. python ops/evidence_packet.py verify-recovery rehearsal-ledger 46937420054 1 1480978469
```

A checksum and restorable workspace copy exist. The owner must
retain a separate copy on independent storage and verify it there.
The live workflow installation commit is `4473098`. Its approval
covered installation only. Keep it unexecuted until separate
authorization and an unchanged official next-event deadline.
