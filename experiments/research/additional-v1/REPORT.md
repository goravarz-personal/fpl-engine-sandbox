# Additional-season recent-five comparison

The Vaastav archive was fetched at the Git commit in `protocol.json`;
both source SHA-256s are recorded there. These seasons are new to this
experiment and exploratory because publication times are missing.
The predeclared validation period was GW8–24 and the policy comparison
was GW27–38. Each origin uses only earlier archived results whose last
kickoff plus three hours precedes an earliest-kickoff-minus-90-minutes
cutoff proxy. Eligibility and prices come from previous-week rows.
Archived xP, later roster files and Assistant Manager records are
excluded. The replay uses season free-transfer caps of two and five,
four-point hits, and no chips for any policy.

| Season | Common weeks | Recent-five with hits | Recent-five free | Shrinkage-3 free | Events free | Hold |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023/24 | 10 | 720 | 737 | 737 | 656 | 596 |
| 2024/25 | 8 | 349 | 369 | 372 | 354 | 303 |

The hit-allowed champion paid 16 points in each season. Compared with
the free-only champion, shrinkage gained zero and three. This separates
the transfer restriction from shrinkage, which gives only a small
incremental result here. Weeks without complete scores for every
policy are omitted from the paired comparison and listed in the
per-week CSV. Published candidate membership, prices and fixture
versions cannot be verified. Net results do not validate a live
model or support changing the provisional forecast champion.

For each season, download the exact source CSV at
`https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/7ca01d3821a68ced454cd1f2195be40ed697629b/data/<season>/gws/merged_gw.csv`.
Save as `<season>.csv` in a common directory, verify the hashes in
the protocol, then run:

```sh
python -m fpl_engine.additional_seasons SOURCE_DIRECTORY OUTPUT_DIRECTORY
```
