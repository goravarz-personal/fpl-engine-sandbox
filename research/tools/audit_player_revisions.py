"""Measure predeadline player metadata drift between two retained GW13 receipts."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.input_archive import read_input_archive
from fpl_engine.role_evidence import official_roles

original = Path("experiments/prospective/2026-27-gw13")
archive = Path("research/sources/official/2026-27-gw13-2026-12-01.zip")
digest = "0201c0dd799121b4d7ca5658e10756180118de3bf979739578a25e602d93863e"
older = official_roles(original)
snapshot, captures = read_input_archive(archive, digest)
raw, evidence = captures["raw_bootstrap"]
with ZipFile(original / "captures.zip") as bundle:
    previous = bundle.read("raw_bootstrap.json")
if sha256(previous).hexdigest() != older["bootstrap_sha256"]:
    raise ValueError("Earlier bootstrap digest mismatch")
if older["week"] != snapshot.week or older["season"] != snapshot.season:
    raise ValueError("Input origins differ")
if datetime.fromisoformat(older["received_at"]) >= evidence.available_at:
    raise ValueError("Inputs are not ordered")

fields = ("team", "element_type", "now_cost", "status", "chance_of_playing_next_round",
          "penalties_order", "direct_freekicks_order", "corners_and_indirect_freekicks_order")
before = {row["id"]: row for row in json.loads(previous)["elements"]}
after = {row["id"]: row for row in json.loads(raw)["elements"]}
common = before.keys() & after.keys()
counts = Counter(field for player in common for field in fields
                 if before[player].get(field) != after[player].get(field))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--injury-evidence", action="store_true")
args = parser.parse_args()
result = {
    "classification": "Receipt-dated GW13 player metadata revisions; no outcomes",
    "bootstrap_sha256": [older["bootstrap_sha256"], evidence.digest],
    "received_at": [older["received_at"], evidence.available_at.isoformat()],
    "common_players": len(common), "added_players": len(after.keys() - before.keys()),
    "removed_players": len(before.keys() - after.keys()),
    "changed_fields": {field: counts[field] for field in fields},
}
if args.injury_evidence:
    first_receipt = datetime.fromisoformat(older["received_at"])
    transitions = Counter((before[p]["status"], after[p]["status"]) for p in common
                          if before[p]["status"] != after[p]["status"])
    returned = []
    for p in sorted(common):
        old, new = before[p], after[p]
        if old["status"] != "i" or new["status"] != "a":
            continue
        stamp = datetime.fromisoformat(new["news_added"]) if new.get("news_added") else None
        coherent = bool(stamp and stamp.utcoffset() is not None and first_receipt < stamp <= evidence.available_at
                        and new["news_added"] != old.get("news_added") and new.get("news"))
        returned.append({"player_id": p, "reported_news_time": stamp.isoformat() if stamp else None,
                         "changed_news_in_receipt_interval": coherent})
    result["injury_status_audit"] = {
        "transitions": {f"{old}->{new}": count for (old, new), count in sorted(transitions.items())},
        "injury_to_available_candidates": returned,
        "classification": "Status transitions alone do not establish return from injury",
    }
print(json.dumps(result, indent=2))
