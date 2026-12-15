# Data acquisition audit

December 2, 2026 IST. [New probe log](research/sources/acquisition-probes-2026-12-02.json) [archive follow-up](research/sources/acquisition-probes-2026-12-02-followup.json), and [earlier log](research/sources/independent-source-probes.json) retain exact request URLs, status, UTC receipt times and hashes. CONNECT 403 is a proxy refusal before a provider response. A 200 confirms access at receipt time. Older notes without a retained exact route cannot establish one.

| Source | Observed blocker or coverage | Required fields and action |
| --- | --- | --- |
| fantasy.premierleague.com/api/bootstrap-static/, /api/fixtures/, /api/event/{gw}/live/ | 200 in retained receipts. Current API provides no archived predeadline bootstrap versions. | Collect official future versions of ID, club, price, position, status, availability, deadline and fixture schedule. Keep checked outcomes separate. |
| github.com/oladeeayo/pl-catalogue | 200. Candidate commit 34243e11a6037bb8d4c84f52fdbc8995a8852d1e lacks independently corroborated release time. | Require evidence binding exact revision or bytes to publication before each deadline. [Manifest](experiments/migration/pl-catalogue-candidate.json) |
| archive.softwareheritage.org origin visits, index.commoncrawl.org index and web.archive.org CDX | Previously CONNECT 403. Follow-up origin visits returned 404, Common Crawl catalogue 200 but both target queries timed out, Wayback CDX returned 503 and archive.org availability returned CONNECT 403. No dated capture was verified. | Recheck the exact repository origin on Software Heritage, rerun specific crawl queries once service is responsive, or seek alternate independent release attestations. |
| raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/2024-25/players_raw.csv and prior fixture/team probes; openfootball/football.json/master/2025-26/en.1.json on the same host | 200. Historical coverage exists, with missing per-deadline publication evidence. One migration score disagrees with the two mirrors. | Use mapped completed-result labels and schedule cross-checks. Preserve independent receipts for historical prices, status and schedule revisions. Openfootball declares public domain. |
| www.premierleague.com/en/managers and sdp-prem-prod.premier-league-prod.pulselive.com/api/v2/matches/{code}, /api/v3/matches/{code}/lineups, /api/v1/matches/{code}/events | Manager index 200. Forty retained match receipts. Earlier search route returned HTTP 404. Historical coverage and exact appointment publication dates remain incomplete. | Acquire dated appointments, team IDs, manager IDs, formations, starters and substitutions. Distinguish manager in a match from effective tenure. |
| raw.githubusercontent.com/statsbomb/open-data/master/data/matches/2/27.json and /statsbomb/open-data/master/data/events/3754217.json | 200. Both manager lists exist for all 380 matches of 2015/16. Earlier audit found 26 reciprocal event links in one match. Modern FPL coverage and ID joins are missing. | Use older evidence for explicitly retrospective research with StatsBomb attribution. Modern duels need explicit linked events and verified player/fixture joins. Shared fixtures establish exposure only. |
| fbref.com/en/comps/9/2025-2026/schedule/2025-2026-Premier-League-Scores-and-Fixtures, api.football-data.org/v4/competitions/PL/matches?season=2025 and data.football-data.org/competitions/PL/2025 | CONNECT 403, also recorded for ESPN and www.football-data.co.uk CSV. Football-data.org documents token-based API access and tier coverage; no provider 401, subscription denial or access entitlement was observed. Exact older ESPN/CSV URLs were not retained. | Prefer mapped public match reports and official FPL historical labels for opponent performance. Where needed, verify authorization and licensing with the provider. |
| inside.fifa.com/international-match-calendars, club news/travel pages and official FPL status/set-piece fields | FIFA and earlier club-page probes CONNECT 403. Bootstrap 200 with current roles/status. FIFA windows alone do not identify call-ups or actual minutes. | Need date-stamped national federation rosters, international competition IDs, minutes and travel, plus dated club injury and role news. Current official receipts provide domestic rest and prospective status only. |
| www.wikidata.org/w/api.php and /wiki/Special:EntityData/Q163995.json, www.premierleague.com/en/clubs/1/arsenal/stadium | 200. Official GW12 match 111 names Emirates Stadium and the Wikidata label and coordinates match. Only one venue joined. | Build stable venue identities and effective fixture assignments. Include alternate grounds. Wikidata statements are CC0. |
| nominatim.openstreetmap.org/search, en.wikipedia.org/wiki/Emirates_Stadium, raw.githubusercontent.com/openfootball/stadiums/master/stadiums/england.md | First two CONNECT 403. Raw path 404. Older proposed FootballData stadium CSV also 404. | Prefer Wikidata; review attribution and usage terms before making additional geographic requests. |
| historical-forecast-api.open-meteo.com/v1/forecast; archive-api.open-meteo.com/v1/archive; previous-runs-api.open-meteo.com/v1/forecast; geocoding-api.open-meteo.com; api.open-meteo.com/v1/forecast | Historical forecast now 200, with 24 hourly rows at Emirates and no identifiable issue time. Archive, previous-runs and geocoder probes were previously CONNECT 403. Current forecast route was reachable. | Require venue, forecast run/issue/availability time and hourly values with a known lead. Use observations and consolidated products as post-match context. Respect Open-Meteo terms. [Venue evidence](research/sources/emirates-weather-feasibility.json) |

The most useful user-controlled allowlist changes, if CONNECT 403 persists, are **archive.softwareheritage.org**, **index.commoncrawl.org**, **web.archive.org** and **inside.fifa.com**. Consider **previous-runs-api.open-meteo.com** only for a documented issue/lead join. Wikidata and historical forecast worked in this session. Allowlisting cannot solve missing provenance, incorrect URLs, provider credentials or inadequate historical coverage. The 404, 503 and timeouts establish endpoint or service failures, without evidence of an account or subscription refusal.

## Label admission

A later official checked receipt can verify a completed match's result, start, minutes or event values. Record its true receipt time. For fitting at a later origin, allow a completed-match label or derived prior statistic if a retained receipt or verifiable public release establishes that the source version was available before that origin. It need not have existed before its own match. Kickoff and final whistle alone cannot establish public availability. Chronological proxies belong to separately labelled exploratory research.

Target values enter evaluation after prediction. Deadline-sensitive prices, availability, status, injuries, fixtures, roles and weather runs need their own origin-specific publication evidence. Preserve confirmed zeros separately from unknowns.

## Deployment

Source-only capture and scheduled settlement have live smoke evidence. Freeze, seal and weekly review paths have unit and archive tests. Persistent deployment, checked settlement, a new guarded forecast and independent performance acceptance remain open. [Runbook](AUTONOMOUS_RUNBOOK.md)

## Observed fixture-ground registry

The [registry](research/sources/observed-venue-registry.json) verifies
40 structured match payloads against retained receipt and archive
hashes. It covers 20 home clubs and 20 ground names in 2026/27 GW9–12.
It records actual fixture assignments and receipt times without assuming
a club always uses the same ground. Ten candidate Wikidata IDs came
from HTTP 200 searches. The remaining ten searches returned provider
HTTP 429 at www.wikidata.org/w/api.php (wbsearchentities). The batch
stopped. Only Emirates has verified coordinate evidence in this
registry. Complete coordinates, independently effective assignment
periods and coverage of any alternates remain open. This rate limit is
a provider throttle, so changing the environment allowlist will not
resolve it. Rebuild the local registry with
PYTHONPATH=. python research/tools/venue_registry.py.

## Cached coordinate expansion

Three bounded Wikidata batches yielded a coordinate for every one of
the 20 observed league grounds. The English article-title batch left
Manchester unresolved; explicit location disambiguation identified
Etihad Stadium Q48159 in Manchester. Raw CC0 packets are compressed and
retained with URLs, receipt times and hashes in research/sources/venue-cache.
Rebuild offline with PYTHONPATH=. python research/tools/merge_venue_coordinates.py.

This completes coordinate coverage for the observed registry, with 40
receipt-linked fixture assignments. It supplies no effective interval
for unobserved fixtures and no evidence that those clubs never switch
grounds. Coordinates are later receipts and do not backdate weather.
Archived manager, injury return, internationals and other as-of
publication blockers remain independent of coordinate coverage.

## Injury-return coverage check

A separate audit of the two digest-bound GW13 bootstrap receipts
found eight status transitions and zero transitions from injured to
available. The dated news field alone would still require matching
source evidence and an appropriate historical origin. No returning
injured group was inferred from doubtful or unrecorded statuses.
Reproduce with PYTHONPATH=. python research/tools/audit_player_revisions.py
--injury-evidence.
[Receipt-backed result](research/sources/official/gw13-injury-status-audit.json)

## Prospective grounds, weather and observed selection

All 10 GW14 grounds were independently retrieved from official
structured match summaries. Fixture ID/code, clubs, and exact kickoff
were checked against retained FPL inputs. The resolved grounds were
matched to receipt-backed coordinates. Open-Meteo current forecasts
were received on December 2 before the GW14 deadline. The retained
weather records have a real receipt timestamp and a null model issue
time. The receipt is the availability bound. The already-frozen GW14
forecasts did not use these inputs. Archived historical observations
remain inadmissible as predeadline forecasts.
[Weather inputs](research/sources/official/weather/gw14-evidence.json)

The observed selection audit verifies 80 team lineups across 20 clubs.
Of 60 consecutive observed pairs, 58 retained the named manager and
two changed. Nine retained starters changed lineup rows within an
unchanged formation under the same manager. These are provider lineup
locations, not inferred roles or direct player matchups. Exact
manager appointment timing, contemporary explicit duels, injury
returns, international workload and dated set-piece changes still
need corroborated source evidence.
[Selection evidence](research/sources/observed-selection-transitions.json)

A fresh official source-only GW14 capture (December 2 IST) retains
nine more receipts, separate from the previously frozen GW14 forecast.
There were 675 common players, ten status changes, ten availability
changes and three changes to the news timestamp. No set-piece rank
changed across the two receipts. No injured-to-available case had
corroborating dated news. This records publication availability of the
actual newer snapshot and does not backdate it.
[Role revisions](research/sources/official/gw14-role-revisions.json)

## Bournemouth–Luton, 2023/24

The official structured match endpoint returned HTTP 200 for league
code 2367698. Its completed fixture is dated March 13, 2024 with a 4–3
score and retains league Matchweek 17. The pinned FPL fixtures.csv maps
the same code and kickoff (fixture ID 162) to FPL GW28. Do not treat
league matchweek and FPL Gameweek as interchangeable. The club's
candidate abandonment article route returned CONNECT 403, so that
request did not confirm the original decision. The completed replay
does not supply missing original GW17 outcomes. No GW17 missing
scores were assigned. [Official and probe evidence](research/sources/gw17-bournemouth-luton-probes.json)

Pinned fixture CSV SHA-256 is
d8521bdbb80edb5141bc17df71bf6026275f2e56fd6a6dc6041b3ae23a39ce6a
at 7ca01d3821a68ced454cd1f2195be40ed697629b in the Vaastav archive.

The official manager profile route returned HTTP 200 HTML without the
named manager or dated appointment data in its server response. The
structured manager candidate endpoint returned HTTP 400. The FA national
squad alternative returned proxy CONNECT 403. These responses establish
no dated tenure or verified international minutes. Retained weather and
lineup context continue to be available at their real receipt times.
[Context probes](research/sources/football-context-probes-2026-12-02.json)

The GW14 source archive now has a reusable usage-label reader. It
recovers 2,691 aligned starts/minutes labels for 675 players from checked
GW9–12 event receipts. Each label carries its actual availability.
The reader excludes current-round labels, cross-club mismatches and
ambiguous starts. It does not manufacture earlier publication times.

### Historical 2022/23 start-label recovery pilot

The Premier League structured provider returned HTTP 200 for
`https://sdp-prem-prod.premier-league-prod.pulselive.com/api/v3/matches/2292810/lineups`.
Pinned season fixtures map the provider match code to FPL fixture 1.
All 22 starting player codes joined to the pinned FPL player table. The
source receipt and all three content digests are recorded in
`research/sources/official/2022-lineup-coverage-pilot.json`. This is evidence
of endpoint access and identity coverage for one fixture. Confirm terms
for retention and downstream redistribution before broader release. Whole
window coverage and contemporaneous publication timestamps remain unknown.

The expanded cached batch covered all 50 finalized GW1–5 fixtures.
Both provider team IDs matched the pinned FPL team identities for
every fixture and all 1,100 starter IDs joined. All 100 team lineups
carried one manager ID each and a formation. Per-fixture HTTP results,
receipts, response digests, identities and formation shapes are in
`research/sources/official/2022-23-lineups-gw1-5.json`. Reproduce with
`research/tools/recover_official_lineups.py FIXTURES PLAYERS TEAMS CACHE`
using the three pinned season tables. The cache is local and preserves
the exact original response bytes. New HTTP requests are bounded and
spaced one second apart. The collector halts on access or rate limits.

### Archived official September 2022 evidence and complete lineup coverage

Wayback replay for the official FPL bootstrap returned HTTP 200 at
2022-09-13 09:16:24 UTC and 2022-09-16 07:51:51 UTC. Both gzip response
digests match the original CDX digests and both Memento headers agree.
They confirm GW7's 2022-09-10 10:00 UTC deadline and checked completion,
and they were independently archived before GW8's 2022-09-16 17:30 UTC
deadline. The 2022-09-09 replay attempt returned Internet Archive
HTTP 503. The reference files and 2026 response times are under
`research/sources/official/2022-23-gw7/`. These payloads prove
bootstrap price observations before GW8. They do not establish a
full predeadline fixture archive or the GW7 free-transfer rule. CDX
returned empty results for the queried September official rules and
fixtures paths.

The league's September 12 statement confirms the pause after Queen
Elizabeth II's death and seven fixtures on the resumption weekend.
The complete pinned FPL calendar shows zero GW7 fixtures. The official
historical lineup collector recovered 166 of 166 finalized matches
through GW18. All 3,652 starters joined to unique FPL fixture/player
identities and positive-minute rows. Current acquisition receipts are
retained separately. No historical timestamp was inferred.
[Premier League statement](https://www.premierleague.com/en/news/2788625)

Three March 2024 Wayback FPL bootstrap replays returned HTTP 200 with
exact original CDX digests and independently timestamped captures
before GW29 or GW30. The closer March 16 replay returned HTTP 503.
The retained GW29 observation is 2024-03-15 16:43:18 UTC and the
chosen GW30 observation is 2024-03-30 10:03:12 UTC. Both expose 838
registered price observations. The queried official fixtures CDX
returned no records for this period. The admitted price reader
checks archive bytes, source URL, original CDX digest, identity,
next event and deadline. Exact prices at the observed capture time
do not establish subsequent price availability or fixture revisions.

All ten GW15 fixtures have a separate early source-only weather
bundle. Official FPL fixture codes and kickoff times match the
official league ground assignments. The existing venue receipt
registry binds coordinates, and hourly Open-Meteo responses have
predeadline receipt times with issue time unknown. The captures
were made on December 2 at 14:54–14:55 UTC, about ten days before
the GW15 deadline. Refresh near the deadline for shorter lead time.
The concurrently captured official player availability was still
for next-event GW14. The morning-to-afternoon comparison covered
675 same-club records with no status or known set-piece rank changes.
No injury return or GW15 availability was inferred.

The next GW7 inquiry used the archive CDX for the official FPL help
root and dated Premier League news wildcard. Both requests returned
upstream connection timeouts, as did the September 2022 Scout archive
query. The live Scout domain and the two official club announcement
candidates for Chelsea and Brighton returned proxy CONNECT 403.
These access failures establish no rule or appointment facts. The
specific GW7 free-transfer treatment remains open and the replay
still ends at GW7. Current-season rules were excluded.

### International selection and explicit event coverage

A pinned StatsBomb Open Data Euro 2024 final probe retained exact
URLs, HTTP and application receipt times and source digests. The
three endpoints returned HTTP 200. Spain and England had 15 and
14 players with timed position stints, including 11 starting roles
apiece, and the fixture identifies the two observed managers.
The existing reciprocal event audit found 21 same-clock opposing
tackle and dispossession pairs among 3,304 events. Source coverage is
limited to this fixture. No rank, zero international workload, injury
timeline, appointment date or FPL player mapping was inferred.
Reproduce by downloading the three URLs from the receipt and
running `research/tools/international_context_probe.py 3943043
MATCHES LINEUPS EVENTS RECEIPTS`. Honor StatsBomb attribution and
data terms. [Pinned source](research/sources/international-context-euro2024-final.json)

Three additional September 2022 historical-rules probes returned
HTTP 503. The Common Crawl September/October 2022 index request for
`fantasy.premierleague.com/help/rules` returned an upstream connection
failure. Wayback CDX for `fantasy.premierleague.com/a/help` in September
and for `fantasy.premierleague.com/help/rules/` August–September
returned upstream timeouts. These responses reveal no GW7 rule.
The 2022/23 replay retains its strict GW7 stop. No new individually
mapped contemporary matchup or dated manager/injury coverage was
admitted.

### Competitive workload probe

The Champions League fixtures/results route at www.uefa.com, Carabao
Cup fixtures/results at www.efl.com, FA Cup fixtures at www.thefa.com and
Arsenal fixture calendar at www.arsenal.com each returned proxy
CONNECT 403. Those failures establish environment access limits for
these requests. No upstream provider response was observed. The
retained FPL and PL sources cover league only. The pinned international
sample has no season-linked workload identity join. See
[workload coverage](research/WORKLOAD_USAGE.md) for admission and fallback.

### Checked underlying event fields

At retained GW13 and GW14 origins, 1,549 and 1,246 positive-minute
single-fixture rows carry explicit official xG, xA, goals, assists,
saves, clean sheets, minutes and defensive contributions. These overlap.
The goal-component diagnostic further requires independently matched
player/club lineups, leaving 98 and 387 players with full recent
support. Public output contains aggregate counts and no ownership.
Still missing are fixture-resolved shot quality against, live opposition
lineups and all-competition workload. An event total cannot be assigned
to one fixture when its source only identifies a double Gameweek.

### Pinned completed-match mirror across three seasons

Downloaded vaastav/Fantasy-Premier-League revision
`7ca01d3821a68ced454cd1f2195be40ed697629b`, `data/{season}/gws/merged_gw.csv`
and `players_raw.csv` for 2023/24 through 2025/26. Requests returned
HTTP 200. Match file download completion times on 3 December 2026
were 17:12:39 UTC. Digests are pinned in the replay for the three
files it consumes. Files remain outside Git. The repository has an
MIT license; upstream football data rights are separate.

After standard position filtering and removal of ten byte-equivalent
duplicate records, the replay admits 86,755 season-scoped FPL
player/fixture rows. All admitted rows have xG, xA, xGC, starts and
saves. Defensive contributions are present only in the 2025/26
mirror sample. Event shots, shots faced, big chances, substitution
timestamps, manager/lineup chronology, all-competition workload and
injury publication are absent. The FPL element and fixture key is
season-local and checked for duplicates, without asserted cross-season
identity or independent publication timestamps. This is exploratory
completed-match data only. See [ability and fixture results](research/ABILITY_FORM_FIXTURES.md)
for evaluation and exact reproduction.

### Team shooting and goalkeeper event evidence

Football-Data 2025/26 `https://www.football-data.co.uk/mmz4281/2526/E0.csv`
returned HTTP 200 at 17:50 UTC on 3 December 2026, a new working path.
The digest is pinned in `research/tools/keeper_shot_evidence.py`; raw
files are not redistributed. Read the provider's source attribution
and usage terms before reuse. Join to the same pinned Vaastav
2025/26 `fixtures.csv`, `teams.csv` and player CSV, matching club,
London kickoff and score. This establishes completed-match agreement
only. No historical release assurance, opponent lineup forecast or
live ingestion is implied. xGC, starts and minutes are separate
player archive fields. Substitution timing and defensive regime
changes remain unverified.

StatsBomb Open Data revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`
provided `matches/2/27.json`, `events/3754217.json` and
`lineups/3754217.json` at 17:44–17:50 UTC. Attribute the data to
StatsBomb and apply its Open Data terms. The pinned match, event and
lineup digests and direct links are retained in the derived report.
This is a single 2015/16 fixture with provider-specific identities.

### Official GW14 source change evidence

The checked GW13 settlement retained another bootstrap before the
same GW14 deadline. Reproduce the same-club/position comparison with
`python -m research.tools.gw14_source_delta`. Across 675 same-club
players, 31 status fields, 32 next-round chances and 32 prices changed.
Fifteen provider news timestamps fall between receipts, and 23 latest
reports include parseable future return text. None of the paired
set-piece order fields changed in these receipts. News timestamps
do not prove injury onset or playing availability. Role ranks are
listed provider roles without verified execution. Both receipt
digests and timing are retained in the report. No evidence fills
gaps in manager, cross-competition workload or historical ownership.

### Official player history endpoint, 7 December 2026

`fantasy.premierleague.com/api/element-summary/{id}/` returned HTTP
200 for Haaland. The sample digest was
`fcdcf9fd4e844e8928573d87307159c4336837b84c95b3ac9a92ee03d8255807`.
The 14 current-season rows include fixture IDs, opponent, venue,
kickoff, starts, minutes and nominal `value`. The `modified` field
was boolean on every row. No independent price publication timestamp
or historical registration field was present. Previous seasons
provide aggregate start/end cost and minutes rather than fixture
snapshots. Use this endpoint for fixture-level completed history
subject to the checked-event and timestamp gates. Verify historical
round prices against a separate predeadline snapshot before use in
ownership or reacquisition experiments. The GW14 row was present
while the official bootstrap still marked GW14 unchecked.

### Structured event schema and direct matchups

Inspected all 40 retained Premier League structured event receipts
in `experiments/context/gw9-gw11/captures.zip` and
`experiments/context/gw12-batch/captures.zip`. The first group has
144 cards, 277 substitutions and 81 goals. The second has 57 cards,
90 substitutions and 33 goals. Goals name scorers and credited
assist actors. Substitutions name the players on and off, and cards
name their recipient. No row supplies an opposing actor for a foul,
tackle, save or duel. This source supports lineup and substitution
history, and cannot establish direct player-versus-player events.
Verified live duel features still require a source with explicitly
linked opposing actors, fixture identities and dated availability.

### GW8 identity and lineup archive, received 8 December 2026

Recovered ten structured Premier League match sheets with official FPL
fixture IDs 71–80, preserving raw match, lineup and event receipts.
The matched FPL GW8 event rows came from the digest-pinned GW13
archive. New provider receipts date to 8 December 10:24 IST and
are evidence only for later prediction origins. The binding capture
SHA-256 is
`9eeb25dd2e4b9a5192e54487cd5eedb24bf6309c57eaf10a2f080a9b98c12bcd`.
Passing the bundle to the strict GW14 xG audit leaves 1,600 eligible
fixture rows and zero changes because the new receipts postdate
GW14. They do not establish club membership for unlisted players.

### Official team shot metrics, received 8 December 2026

Recovered the public Premier League structured
`/api/v3/matches/{provider_code}/stats` endpoint. All 40 mapped
prior fixtures returned HTTP 200. Match IDs and full-time scores
reconcile to the retained structured match receipts. Across 80 team
rows, all have shots, shots on target and xG, 79 have saves and
xG on target, and 71/67/56 have corner, set-play and direct free-kick
attempts respectively. The raw receipts and manifest reproduce the
audit offline via `python -m research.tools.official_team_shots`.
The actual 8 December receipt times exclude all 40 rows from GW14.
Team shot aggregates provide no individual duel or keeper shot link.

Legacy completed-match research using pinned public sources joined
378/379/379 of 380 fixtures in 2022/23, 2023/24 and 2024/25.
The feature timing remains exploratory. 2022/23 has 267 contradictory
90-minute goalkeeper rows with starts=0, which were excluded.

The same official shot collector verified ten additional GW8 matches.
All 20 club rows have shots, on-target shots and xG. Run
`python -m research.tools.official_team_shots --batch gw8`.
New checked GW13 and GW14 match sheets now contribute another
20 match identities for later origins, including the official GW14
same-round kickoff revision. Their actual 8 December receipt times
remain binding.

The twelve-round readiness archive joins all 120 official GW3–14
fixture identities to provider match sheets and team-shot receipts.
Additional raw GW3–7 FPL and provider records were collected on
8 December and preserved separately. Their timestamps support
later origins only. The readiness tool checks market-calendar
identity and feature availability without generating a forecast.

### Cross-competition identity readiness, 9 December 2026

The verified StatsBomb Euro final receipt resolves 22 starters and
seven substitutes with positive participation. The retained kickoff has
no UTC offset, no independent player-to-FPL bridge was established for
the relevant origin, and the receipt date cannot establish earlier
publication. Zero records passed the strict FPL workload gate. The
pinned download and reuse conditions are in
[workload coverage](research/WORKLOAD_USAGE.md).

### Team tactical proxy coverage, 9 December 2026

From the 120 digest-bound modern match-stat receipts, all 240 club
sides have possession, final-third entries and opponent-box touches.
The provider also supplies 235 attacking-third recovery rows, 216
big-chance rows, 186 fast-break shot rows and 180 set-play rows.
Penalty exposure is sparse (104 rows). Absence is unknown, not zero.
These are team proxies; they do not identify individual presses,
defensive channels or opposing player events. Reproduce with
`python -m research.tools.team_style_evidence`.

### Historical player events

The Figshare article API at `api.figshare.com/v2/articles/7734545`
returned a CONNECT 403 on 9 December. A pinned public Wyscout
derivative on raw.githubusercontent.com returned HTTP 200 for the
index and inspected event file. The mirror declares CC BY 4.0 and
attributes the data to Pappalardo et al., Scientific Data (2019),
DOI 10.1038/s41597-019-0247-7. The English index contains 380 matches
from 2017/18. The checked sample reconciles 1,479 of 1,593 entries to
provider roster IDs, with 114 unattributed entries. It includes 15
shot events, 10 corners, one penalty and 335 duel-coded entries.
The sample does not establish opponent pairs for those duels,
modern coverage, FPL identity or historical predeadline publication.
Source URLs and SHA-256 digests are in the generated audit. It is
suitable for exploratory event extraction and identity testing.

### Modern player-level match commentary

The official Premier League structured `/api/v2/matches/{code}/commentary`
endpoint returned 19 successful English-language pages across all ten
checked GW14 fixtures. Digests and actual receipts from 9 December
2026 at approximately 21:40 IST are retained. The parser reconciles
the pagination chain, fixture and named squad IDs, full-time scores,
player club and timestamp. It recorded 291 described attempts and
98 on target versus 284 and 96 in official team statistics. Thirteen
of 20 team sides reconciled both totals. The report retains 206
described chances with a same-team assister, 71 positive named
shooter–opposition goalkeeper links, 25 creators described after set
pieces, three penalty scorers and one direct free-kick shooter.
Commentary is incomplete for broader event counts, taker estimates
and player xG. The archived rollout cannot use these 9 December
receipts at the earlier GW14 deadline. Raw prose is retained only
in the local Cloud cache. Public artifacts contain derived coverage,
source URLs and digests. Confirm reuse terms before broader republication.

The GW13 batch used the same endpoints and matching rules with a
separate contemporaneous receipt manifest. The combined 20 fixtures
have seven with both team sides fully reconciled, 97 positively
observed mapped shooters in that subset and 126 positive mapped
shooter–keeper links overall. Only eight players had positive shot
events in at least two fully reconciled fixtures. No assumption about
unobserved shots, starts, player xG or prior publication was applied.
