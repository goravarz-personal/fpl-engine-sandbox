# Private on-demand FPL recommendation

The stable command uses Recent Five. It reads public data and prints
advice to your terminal. Keep the squad JSON and any redirected output
in private storage outside the checkout. This command does not seal
an experimental forecast, call a private FPL account or execute moves.

## Invoke the champion

Use the repository's pinned Python and requirements. For the next
official Gameweek, run:

```sh
python -m fpl_engine.recommend /private/current-squad.json \
  --rules configs/official-2026-27.json --club-games 5 --format text
```

Use `--format json` for automation. Choose a three- or five-match
rolling view. Add `--allow-hit` to compare at most one paid move beyond
the supplied free transfers. It earns a recommendation only if the
immediate projected net justifies the deduction. A tie favors fewer
moves. No transfer is mandatory. Add `--rolling-sequence` for a slower
free-only path that carries hypothetical ownership and bank between
deadlines. Add `--compare-chips` for separate immediate alternatives,
using the same resources and season rules. These alternatives preserve
Free Hit carry rules. They do not drive the recommendation because
future chip opportunity cost is unmeasured.

Supply the official **target** Gameweek as `current_gameweek`. Use
the canonical fields in `examples/hypothetical-gw14-squad.json`:

- `purchase_prices` contains 15 pairs of official player ID and price
  paid in tenths of a million pounds, such as `[42, 65]`.
- `bank_tenths` is cash in the same units. `free_transfers` is the
  allowance displayed in FPL for the target round.
- `played_chips` is the chronological list of `[week, chip]` already
  used. Supply an empty list only if verified. Eligibility is derived
  from this history and the official season profile.
- Optional `selling_prices` uses the same pair format and cross-checks
  the official-price calculation.

For a screenshot or text, transcribe all 15 players, resolve each
official ID against FPL, and confirm paid or selling prices and manager
resources with the owner before use. Purchase basis is required even
if a screenshot shows only a selling price. Previous XI and captain
can be retained as notes, but do not constrain the optimizer. Arbitrary
keep/sell restrictions and conditional analysis for unknown finances
remain unsupported.

Live mode discovers the official next round, then checks it again
against the loaded bootstrap and official season rules. A prior round
with unfinished or unchecked data remains provisional. It contributes
no history to the forecast. Unavailable advanced features leave the
baseline path usable. Current selection uses the same public price and
fixture snapshots for all alternatives. The default rolling scenario holds the post-transfer squad, counts club
matches rather than Gameweeks and discounts later matches. The optional
sequential path carries states at fixed market prices and eligibility.
Full-season chip timing is outside this command. Chip eligibility is
shown in JSON. Descriptive usage ignores unverified
starts or minutes. For doubles, trailing completed fixture form provides
per-fixture points across all assigned fixtures. No injury effect is
inferred from official news, which is included for review.

Optionally pass `--prior-archives /path/to/sealed` and
`--settlements /private/audits` in live mode to settle existing
genuine archives via the existing official settlement engine.
Settlement files are separate and protected trial directories are
rejected as output. Without a sealed prior forecast the command
reports prospective comparison as unavailable.

## Reproduce the full-pool historical demonstration

The 15-player example is the existing public hypothetical squad at
the archive's GW14 origin. It is not a user's squad. The target and
snapshot are archived inputs, and the output is a lab demonstration.

```sh
python -m fpl_engine.recommend examples/hypothetical-gw14-squad.json \
  --rules configs/official-2026-27.json \
  --archive research/sources/official/2026-27-gw14-2026-12-02.zip \
  --sha256 7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c \
  --format text
```

| Capability | Operational status |
| --- | --- |
| Official player, price and fixture refresh with checked results only | Software tested; archived full-pool demonstration |
| Recent Five immediate points, availability flags, descriptive usage | Recent Five provisional champion; usage feed descriptive only |
| Budgeted hold, free moves, optional limited hits, XI, captain, ordered bench | Operates on the same resources; software tested |
| Three or five club-match advice | Default fixed squad and optional free-only sequence; no new prospective validation |
| Current chip eligibility | Rule checked; immediate chip comparisons optional, recommended action holds |
| Existing genuine forecast settlement | Existing checked-result integration; no forecast reconstructed |
| Tactical, opponent-event, all-chip and conditional ownership planning | Research paths only; no operational promotion |

## Decision-policy audit

The stable selector maximizes immediate expected net points over the
generated legal actions. It breaks exact ties by fewer transfers.
Captain projection and immediate hit deductions enter that score.
Neither rolling totals nor simulated risk rank the stable actions.
The optional rolling and fixed-squad optimization objectives
are diagnostics and can use different continuations.

Add `--decision-audit` to compare the same first actions under a
single free-only continuation at the captured prices, playing
eligibility and club-match horizon. Before starting the continuation,
each action carries its own purchase basis, bank and free transfers.
Future points use the same XI and captain scoring convention as the
first Gameweek. An unpromoted challenger ranks expected cumulative
net over that bounded horizon, then immediate net, terminal free
transfers and fewer first moves. There are no conversion weights
between current points, future points and transfer credits. No
value is assigned beyond the horizon. Paid deductions are charged
once. All compared paths hold chips.

The audit also shows shared prior-only empirical immediate
scenarios with a lower-tail score and fraction below the stable
decision. The experimental captain and bench alternatives are
chosen and scored on separate seeded draws from the same history.
The draws include genuine FPL autosub and captain fallback rules.
They are uncalibrated and do not rank operational actions. A fresh
outcome dataset is required to evaluate them. The audit is optional
and can be slower than the stable path.

For a confirmed plain-text transcription, pass
`--squad-format transcription` instead of JSON. Use one line each
for `current_gameweek 14`, `bank_tenths 8`, and `free_transfers 2`.
Add exactly 15 `player OFFICIAL_ID PURCHASE_TENTHS [SALE_TENTHS]`
lines and either `played_chips none` (when confirmed) or chronological
`chip WEEK OFFICIAL_CHIP_NAME` lines. This adapter never guesses a
purchase price from a displayed selling price. It uses the same budget,
sale-price, season and chip checks as JSON. Keep the transcription in
private local storage.

### Public purchase history

For an already published deadline squad, call
`fpl_engine.public_ownership.reconstruct_purchase_bases` with the
`picks` from `/api/entry/{id}/event/{event}/picks/`, the transfer
records from `/api/entry/{id}/transfers/`, the complete `chips`
history from `/api/entry/{id}/history/`, and the corresponding
official deadline. Keep the inputs and results local. Known values
are in FPL price units of £0.1m. Unknown values require a confirmed
purchase basis before using the recommendation CLI. Use the actual
bank, free transfers, chip inventory and squad for today's run.
A public deadline squad is historical, and Free Hit picks are temporary.

Immediate chip comparisons optimize the starting XI and captain
points on the same basis as ordinary alternatives. The projected
advantage displayed for Wildcard excludes its future opportunity
cost and should be interpreted as immediate only.
With `--compare-chips`, a separate rolling Wildcard sensitivity
uses the supplied `--club-games 3` or `5` and holds the resulting
squad after the first move on both paths. Its objective includes
XI points each week and the first captain bonus. It omits future
transfer decisions, later captain bonuses and chip opportunity cost.

For a local GW14 actual-squad audit, see
[GW14 transfer attribution and private audit](../research/GW14_TRANSFER_ATTRIBUTION.md).
The audit accepts a digest-bound owner-confirmed deadline selection
outside the checkout and verifies it against official checked outcomes.
