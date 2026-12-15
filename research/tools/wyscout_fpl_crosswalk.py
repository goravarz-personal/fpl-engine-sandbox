"""Audit candidate FPL links for one pinned historical event sample."""

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from unicodedata import normalize

from research.tools.wyscout_event_readiness import DIGEST, MATCH, coverage

FPL_DIGEST = "1d8288bad9994994070100b23a4fc2b28efeb79d8be13c9e6f6be559c1c9369d"
SOURCE = ("https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/"
          "7ca01d3821a68ced454cd1f2195be40ed697629b/data/2017-18/gws/merged_gw.csv")


def name_key(name):
    return "".join(c for c in normalize("NFKD", name.casefold()) if c.isalnum())


def candidate_links(events, rows):
    match_rows = [r for r in rows if (r["kickoff_time"], r["team_h_score"], r["team_a_score"])
                  == ("2017-11-26T16:00:00Z", "1", "2")]
    fixture, = {r["fixture"] for r in match_rows}
    candidate_ids, conflicts, unresolved = {}, [], []
    for team, home in (("1673", "True"), ("1625", "False")):
        sides = [r for r in match_rows if r["was_home"] == home and int(r["minutes"]) > 0]
        observed = {e["playerId"] for e in events["events"] if str(e["teamId"]) == team and e["playerId"]}
        for entry in events["players"][team]:
            pid = entry["playerId"]
            if pid not in observed:
                continue
            profile = entry["player"]
            key = name_key(f'{profile["firstName"]} {profile["lastName"]}')
            matched = [int(r["element"]) for r in sides if name_key(r["name"]) == key]
            if len(matched) == 1 and matched[0] not in candidate_ids.values():
                candidate_ids[pid] = matched[0]
            elif matched:
                conflicts.append(pid)
            else:
                unresolved.append(pid)
    return {"candidate_fpl_fixture": int(fixture), "exact_name_side_positive_minutes": candidate_ids,
            "ambiguous_provider_players": sorted(conflicts), "unmatched_provider_players": sorted(unresolved)}


def run(events_path, fpl_path):
    events, fpl = events_path.read_bytes(), fpl_path.read_bytes()
    if sha256(events).hexdigest() != DIGEST or sha256(fpl).hexdigest() != FPL_DIGEST:
        raise ValueError("Historical crosswalk sources differ from pinned bytes")
    payload = json.loads(events)
    coverage(payload)
    return {"classification": "Exploratory candidates only; no independently verified identity or publication",
            "provider_match": MATCH, "fpl_archive_source": SOURCE, "fpl_archive_sha256": FPL_DIGEST,
            **candidate_links(payload, csv.DictReader(io.StringIO(fpl.decode("latin-1"))))}


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, separators=(",", ":")))
