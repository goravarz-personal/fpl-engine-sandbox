"""Audit a licensed, pinned historical event sample in the provider namespace."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

REVISION = "ebc4c54c1093c420a81ce442c69e4186fab33bb4"
MATCH = 2499841
DIGEST = "ff684c14a44d01e900484da95875607e2a03052633fc14fdf1dee12ff1b35b32"
INDEX_DIGEST = "19fc36cb7fe933a2f87bcdd83269dc3b8fb9bcba67958456166ec50d4bcea51f"
BASE = f"https://raw.githubusercontent.com/koenvo/wyscout-soccer-match-event-dataset/{REVISION}/processed"


def coverage(payload):
    teams = set(payload["teams"])
    if len(teams) != 2 or teams != payload["players"].keys():
        raise ValueError("Event participant teams are ambiguous")
    roster = {team: {p["playerId"] for p in players} for team, players in payload["players"].items()}
    seen, tally = set(), Counter()
    for event in payload["events"]:
        team, player = str(event["teamId"]), event["playerId"]
        if event["matchId"] != MATCH or team not in roster or event["id"] in seen:
            raise ValueError("Unreconciled or duplicate provider event")
        seen.add(event["id"])
        if player == 0:
            tally["unattributed"] += 1
            continue
        if player not in roster[team]:
            raise ValueError("Unreconciled event player")
        tally["attributed"] += 1
        if event["eventName"] in ("Shot", "Duel"):
            tally[event["eventName"].lower()] += 1
        if event["subEventName"] in ("Corner", "Free kick cross", "Free kick shot", "Penalty"):
            tally[event["subEventName"].lower()] += 1
    return {"provider_teams": len(teams), "roster_entries": sum(map(len, roster.values())),
            "events": len(seen), "coverage": dict(tally)}


def run(index, match):
    index_bytes, match_bytes = index.read_bytes(), match.read_bytes()
    if sha256(index_bytes).hexdigest() != INDEX_DIGEST:
        raise ValueError("Pinned event index digest changed")
    if sha256(match_bytes).hexdigest() != DIGEST:
        raise ValueError("Pinned event sample digest changed")
    indexes = re.findall(r"^\|\[(\d+)\]\(files/\d+\.json\)\|([^|]+)\|[^|]+\|matches_England\.json\|$",
                         index_bytes.decode(), flags=re.MULTILINE)
    if len(indexes) != 380 or len({key for key, _ in indexes}) != 380:
        raise ValueError("Unexpected English competition index")
    label = dict(indexes)[str(MATCH)]
    return {"classification": "Completed 2017/18 provider event sample, exploratory only",
            "provider_match_id": MATCH, "match_label": label, "indexed_english_matches": len(indexes),
            "match_sha256": DIGEST, "index_sha256": sha256(index_bytes).hexdigest(),
            "source": f"{BASE}/files/{MATCH}.json", "index_source": f"{BASE}/README.md",
            "verified_fpl_identity": False, "verified_historical_publication": False,
            "verified_direct_duel_links": False, **coverage(json.loads(match_bytes))}


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True, separators=(",", ":")))
