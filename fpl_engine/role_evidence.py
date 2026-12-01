"""Summarize official predeadline role and availability evidence without backfill."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from fpl_engine.forecast import before_deadline
from fpl_engine.settlement import archived_snapshot

ORDER_FIELDS = ("penalties_order", "direct_freekicks_order", "corners_and_indirect_freekicks_order")


def official_roles(artifact):
    record, digest, snapshot = archived_snapshot(artifact)
    with ZipFile(artifact / "captures.zip") as captures:
        manifest = json.loads(captures.read("manifest.json"))
        evidence = manifest["raw_bootstrap"]
        raw = captures.read("raw_bootstrap.json")
    if sha256(raw).hexdigest() != evidence["sha256"] or not before_deadline(
        datetime.fromisoformat(evidence["received_at"]), snapshot.deadline,
    ):
        raise ValueError("Role receipt is not bound to a predeadline capture")
    bootstrap = json.loads(raw)
    next_event = next((event["id"] for event in bootstrap["events"] if event["is_next"]), None)
    records = []
    for player in bootstrap["elements"]:
        reported = player.get("news_added")
        if reported and not before_deadline(datetime.fromisoformat(reported), snapshot.deadline):
            reported = None
        row = {
            "id": player["id"], "official_position": player["element_type"], "club": player["team"],
            "status": player.get("status"), "news_added": reported,
            "next_availability": player.get("chance_of_playing_next_round") if next_event == snapshot.week else None,
        }
        row.update({field: player.get(field) for field in ORDER_FIELDS})
        records.append(row)
    return {
        "classification": "Receipt-dated prospective role snapshots, not historical availability",
        "forecast_sha256": digest, "bootstrap_sha256": evidence["sha256"],
        "received_at": evidence["received_at"], "season": snapshot.season, "week": snapshot.week,
        "availability_applies": next_event == snapshot.week,
        "coverage": {field: sum(row[field] is not None for row in records)
                     for field in (*ORDER_FIELDS, "news_added", "next_availability")},
        "players": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    print(json.dumps(official_roles(args.artifact), indent=2))


if __name__ == "__main__":
    main()
