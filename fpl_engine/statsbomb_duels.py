"""Audit documented StatsBomb tackle/dispossession links for source feasibility."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def linked_tackles(rows):
    """Find reciprocally linked opponent events at the same match clock."""
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate event ID in match")
    for event in rows:
        if event["type"]["name"] != "Duel" or event.get("duel", {}).get("type", {}).get("name") != "Tackle":
            continue
        linked = []
        for identifier in set(event.get("related_events", ())):
            other = by_id.get(identifier)
            if (
                other is None or other["type"]["name"] != "Dispossessed"
                or event["id"] not in other.get("related_events", ())
                or event["period"] != other["period"] or event["timestamp"] != other["timestamp"]
                or event["team"]["id"] == other["team"]["id"]
                or not event.get("player") or not other.get("player")
                or event["player"]["id"] == other["player"]["id"]
            ):
                continue
            linked.append(other)
        if len(linked) == 1:
            yield event["id"], linked[0]["id"]


def audit(payload: bytes) -> dict:
    rows = json.loads(payload)
    return {
        "classification": "Post-hoc StatsBomb Open Data adapter feasibility; no deadline provenance",
        "sha256": sha256(payload).hexdigest(), "events": len(rows),
        "reciprocal_tackle_dispossession_links": sum(1 for _ in linked_tackles(rows)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match_events", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.match_events.read_bytes()), indent=2))


if __name__ == "__main__":
    main()
