"""Audit public news and roles between two GW14 predeadline receipts."""

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from zipfile import ZipFile

from fpl_engine.availability import reported_return
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.role_evidence import ORDER_FIELDS, role_transitions
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.replay_checked_gw13 import RECEIPTS


def run():
    snapshot, captures = read_input_archive(GW14, SHA14)
    old_raw, old_receipt = captures["raw_bootstrap"]
    with ZipFile(RECEIPTS) as source:
        raw = source.read("bootstrap.json")
        note = json.loads(source.read("receipts.json"))["bootstrap"]
    new_time = datetime.fromisoformat(note["received_at"])
    if sha256(raw).hexdigest() != note["sha256"] or not before_deadline(new_time, snapshot.deadline):
        raise ValueError("Expected verified public GW14 follow-up before the deadline")

    def extract(payload, received, digest):
        data = json.loads(payload)
        targets = [row for row in data["events"] if row["is_next"]]
        if len(targets) != 1 or (targets[0]["id"], datetime.fromisoformat(targets[0]["deadline_time"])) != (
            snapshot.week, snapshot.deadline
        ):
            raise ValueError("Role comparison needs the same official upcoming deadline")
        rows = []
        for row in data["elements"]:
            item = {"id": row["id"], "club": row["team"], "position": row["element_type"],
                    "status": row["status"], "chance": row["chance_of_playing_next_round"],
                    "price": row["now_cost"], "news_added": row.get("news_added"),
                    "reported_return": reported_return(row, received) is not None}
            item.update((key, row.get(key)) for key in ORDER_FIELDS)
            rows.append(item)
        return {"season": snapshot.season, "received_at": received.isoformat(),
                "bootstrap_sha256": digest, "players": rows}

    old = extract(old_raw, old_receipt.available_at, old_receipt.digest)
    new = extract(raw, new_time, note["sha256"])
    earlier = {r["id"]: r for r in old["players"]}
    changes = Counter()
    for r in new["players"]:
        prior = earlier.get(r["id"])
        if prior is None or (prior["club"], prior["position"]) != (r["club"], r["position"]):
            continue
        for field in ("status", "chance", "price"):
            changes[field] += r[field] != prior[field]
        if r["news_added"]:
            reported = datetime.fromisoformat(r["news_added"])
            changes["new_news_timestamp"] += old_receipt.available_at < reported <= new_time
        changes["latest_parseable_return"] += r["reported_return"]
    return {"classification": "Receipt-dated official fields, no inferred onset or role responsibilities",
            "field_changes": dict(changes), "set_piece_ranks": role_transitions(old, new)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
