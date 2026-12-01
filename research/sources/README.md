# Source admission audit

On 1 December 2026 (IST), the openfootball 2025/26 final results JSON
returned HTTP 200. Its retained bytes are public domain per the upstream
README. Its kickoff clock is consistent with Europe/London time on
all 380 joins. The source's current copy contains no per-origin
publication history, player universe, prices or availability. It is
used for a completed-fixture integrity audit only.

The one score disagreement is Liverpool–Manchester United, 19 October
2025. Migration has 0–1. The independent copy and the Vaastav mirror of
FPL fixture 75 both have 1–2. The second lookup recorded a fixture CSV
SHA-256 of `2d7e3950d346df14ca486cb09e9b9ba406d37d943775244eed06cdc021ffb3a9`
and team CSV SHA-256 of `b29df099cb0ad25413e284e53116099b0e0496874f99743dbc0870d8241b46c5`.
Do not use the disputed migration score as a final label. Existing
rolling research uses fixture identity and kickoff there. Current
forecast and historical replay modules do not consume those two score
columns. Migration bytes are preserved.

The official bootstrap returned HTTP 200 and carried unchecked GW13
and GW14, with GW16 scheduled for 4:30 p.m. IST on December 19. It is a
current receipt and cannot validate the historical publication of an
earlier state. Official settlement of both GW13 archives and paired GW14
returned pending. Recheck the live event guard before any new capture.

Recent independent source probes found:

- StatsBomb Open Data index and two league match exports were accessible.
  Its Premier League scope is 2003/04 and 2015/16. Data update fields
  do not show availability around historical deadlines. An inspected
  2015/16 events file contains related event IDs and player identities,
  which could support exploratory review of explicitly documented
  interactions after semantic validation. It cannot supply recent
  opponents, individual duels inferred from coappearance, or verified
  point-in-time model inputs.
- Club travel pages, ESPN, the football-data.co.uk CSV, Wayback CDX,
  and the Open-Meteo previous-runs subdomain returned CONNECT 403.
  The proposed FootballData stadium CSV returned 404. No venue coordinates
  or weather matches were admitted.

Reproduce the migration score and kickoff audit:

```sh
python -m fpl_engine.fixture_source_audit \
  'artifacts/migration/legacy/FPL-Core-Insights-main/data/2025-2026/By Gameweek' \
  research/sources/openfootball-2025-26.json
```

Sources: [openfootball results](https://raw.githubusercontent.com/openfootball/football.json/master/2025-26/en.1.json), [openfootball README](https://github.com/openfootball/football.json), [Vaastav fixture mirror](https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/2025-26/fixtures.csv), [Vaastav team mirror](https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/2025-26/teams.csv), [StatsBomb Open Data](https://github.com/statsbomb/open-data), [official bootstrap](https://fantasy.premierleague.com/api/bootstrap-static/).

## Migration archive field coverage

`migration-context-coverage.json` inventories only Premier League
matches, using the migration fixture ID marker. The 2025/26 lineups and
incidents span 380 matches. Travel distance, temperature and wind are
present for 48 matches each and weather text for 36. No source receipts
or forecast issue times were identified in those columns. Secondary
incident player fields include substitutions and cannot identify an
opponent duel without event-specific semantics. Collection coverage is
separate from feature eligibility, so these fields were not admitted.

Reproduce with `python -m fpl_engine.archive_context_audit
artifacts/migration/legacy/FPL-Core-Insights-main/data`.

## Historical release admission

Use `load_deadline_release` when an independently trusted receipt binds
a historical release manifest. The manifest declares season, Gameweek,
an offset-aware deadline, release revision and SHA-256 for each of
`players`, `fixtures` and `history`. Retain the manifest bytes and
independent publication evidence separately. The loader verifies the
manifest digest, revision, requested origin, strict predeadline timing,
each input digest and existing snapshot rules. A publisher-provided
manifest or commit's author date alone does not prove public availability.
The software regression uses a synthetic receipt. No historical release
was admitted through this path.

For verified venue integration, `capture-context` accepts
`--venue-receipt MANIFEST EVIDENCE` with the weather coordinates and HTTPS
source. The manifest identifies the season and contains fixture/venue
assignments with `fixture_id`, `venue_id`, coordinates, `effective_from`
and optional `effective_until` timestamps. The evidence is a JSON
`CaptureEvidence` record from a separately trusted source. The join
rejects absent, expired, overlapping or inconsistent venue assignments.
No candidate venue receipt was independently admitted.

## Additional source acquisition

The [dated probe log](independent-source-probes.json) records 11 archive,
venue, league and event requests, with hashes for successful responses.
Software Heritage origin visits and Common Crawl were blocked by the
network proxy. The official stadium page was reachable, but the retained
HTML still did not establish fixture-to-coordinate assignments.
The archive publication and venue acceptance gates therefore stay open.

The [StatsBomb Open Data event specification](https://raw.githubusercontent.com/statsbomb/open-data/master/doc/Open%20Data%20Events%20v4.0.0.pdf)
documents explicit related event IDs, tackles and dispossessions. The
adapter check found 26 reciprocal, same-clock opposing links in one
2015/16 match payload with 3,732 events. It excludes unlinked coappearance
and ambiguous event relationships. This is assessment of source format,
using StatsBomb Open Data. It supplies neither a publication date at a
historical deadline nor any contemporary FPL player linkage.

```sh
curl -fsSL https://raw.githubusercontent.com/statsbomb/open-data/master/data/events/3754217.json -o /tmp/fpl-statsbomb-3754217.json
python -m fpl_engine.statsbomb_duels /tmp/fpl-statsbomb-3754217.json
```

A new [GW13 input-only source bundle](official/2026-27-gw13-2026-12-01.zip)
contains 10 official and normalized receipts obtained before the official
deadline. It contains 675 eligible players, 380 scheduled fixtures, and
3,360 earlier fixture observations. The fixture assignment and kickoff
times matched the original GW13 source capture for all scheduled fixtures.
This is a current receipt, acquired about 23 hours after the original.
It does not establish availability at any earlier deadline.
Reproduce with `PYTHONPATH=. python research/tools/audit_new_input.py`.
