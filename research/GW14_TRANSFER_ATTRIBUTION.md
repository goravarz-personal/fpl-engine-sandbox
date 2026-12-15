# Checked GW14 decision attribution

The public hypothetical hold, immediate-free and rolling-free choices
were regenerated from the same pinned GW14 archive and starting resources.
They are separate from the original 101-to-47 and 6.25-to-19 hypothetical
draft settlements. Those frozen drafts have different starting states
and no player vectors, so their player-level misses cannot be attributed.

The regenerated choices projected 83.50, 87.00 and 87.00. Checked scores
were 40, 25 and 25. Both transfer paths sold Gabriel and bought Ajer.
They projected 4.0 and 7.5 respectively, and each played 90 minutes.
Their actual points were 10 and 2, an eight-point starting-XI loss.
McBurnie captained all three paths and did not appear. The hold vice
Gabriel supplied ten captain points. The transfer vice Konsa supplied
three, accounting for the other seven lost points. Autosubstitution
added three points to every path. All hit deductions were zero.

The pinned market listed McBurnie as available, with three prior starts
and a 87.67-minute prior average. The regenerated model projected him
at 9.75; its displayed gross assumed his captain points and omitted
the vice fallback. Both moved defenders were also marked available
with three prior starts. This establishes a realized return reversal
and a vice-fallback cost. A single checked round cannot separate longer-term
ranking bias from ordinary variance, prove a medical cause for absence,
or establish a general case against free transfers.

Reproduce the public artifact from the repository root.

```bash
python -m research.tools.gw14_transfer_attribution
```

## Actual private selection

The actual owner lineup, chip, paid hits and checked net remain
unavailable. Keep all such data outside the repository. Supply a JSON
file with `season`, `week`, `deadline`, `starters` (the original XI),
`bench` (reserve goalkeeper and outfield bench in priority order),
`captain`, `vice`, `chip` (the normalized season value or null),
`hit_points` and `official_net_points`. Use the confirmed official
record rather than inferring the original squad from the scoring XI.
If the FPL display reports gross points, subtract the recorded transfer
deduction to obtain the official net. Retain the JSON digest separately.
The command checks the official outcome identity and reconciles every
point before writing an exclusive local output with mode 0600.

```bash
python -m research.tools.gw14_private_audit \
  /private/actual-gw14.json ACTUAL_SHA256 /private/check-gw14.json
```

A Wildcard comparison additionally requires the genuine original frozen
recommendation and separately retained digest, common pre-transfer ledger
digest in both files (`initial_state_sha256`), the actual complete
`incoming` and `outgoing` player ID lists, and source receipts matching
the original Wildcard inputs. The shared ledger must cover owned IDs,
purchase prices, bank, free transfers, and chip availability. It can stay
private. The digest check binds the caller's retained evidence and does
not independently prove the input was published at its claimed time.

If those artifacts exist, append `--wildcard /private/wildcard.json
--wildcard-sha256 WILDCARD_SHA256` and, for a different retained
predeadline archive, `--private-input-archive /private/deadline.zip
--private-input-sha256 ARCHIVE_SHA256`. The command does not generate
a new historical Wildcard or infer missing forecasts or transfer history.
