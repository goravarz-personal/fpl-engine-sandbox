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


def role_ranks(row):
    """Keep absent ranks unknown and reject invalid rank encodings."""
    values = tuple(row.get(field) for field in ORDER_FIELDS)
    if any(rank is not None and (type(rank) is not int or rank < 1) for rank in values):
        raise ValueError("Set-piece ranks must be positive integers or missing")
    return values


def role_transitions(earlier, later):
    """Compare ordered same-season receipts without imputing missing ranks."""
    if (earlier["season"] != later["season"]
            or not before_deadline(datetime.fromisoformat(earlier["received_at"]),
                                   datetime.fromisoformat(later["received_at"]))):
        raise ValueError("Role comparison requires ordered captures from one season")
    previous = {row["id"]: row for row in earlier["players"]}
    current = {row["id"]: row for row in later["players"]}
    paired = [identifier for identifier in previous.keys() & current.keys()
              if previous[identifier]["club"] == current[identifier]["club"]]
    totals = {field: dict(paired_known=0, changed=0, gained=0, lost=0) for field in ORDER_FIELDS}
    for identifier in paired:
        for field, old, new in zip(ORDER_FIELDS, role_ranks(previous[identifier]), role_ranks(current[identifier])):
            totals[field]["paired_known"] += old is not None and new is not None
            totals[field]["changed"] += old is not None and new is not None and old != new
            totals[field]["gained"] += old is None and new is not None
            totals[field]["lost"] += old is not None and new is None
    return {"same_club_players": len(paired), "fields": totals,
            "bootstrap_sha256": [earlier["bootstrap_sha256"], later["bootstrap_sha256"]],
            "received_at": [earlier["received_at"], later["received_at"]]}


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
    eligible = {player.player_id: player.club for player in snapshot.players}
    records = []
    for player in bootstrap["elements"]:
        if eligible.get(player["id"]) != player["team"]:
            continue
        reported = player.get("news_added")
        if reported and not before_deadline(datetime.fromisoformat(reported), snapshot.deadline):
            reported = None
        row = {
            "id": player["id"], "official_position": player["element_type"], "club": player["team"],
            "status": player.get("status"), "news_added": reported,
            "next_availability": player.get("chance_of_playing_next_round") if next_event == snapshot.week else None,
        }
        row.update(zip(ORDER_FIELDS, role_ranks(player)))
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
    parser.add_argument("--archive-transitions", action="store_true")
    args = parser.parse_args()
    result = archived_transitions(args.artifact) if args.archive_transitions else official_roles(args.artifact)
    print(json.dumps(result, indent=2))


def archived_transitions(root: Path) -> dict:
    """Count observed changes in archived FPL position and set-piece metadata."""
    from collections import Counter, defaultdict

    import pandas as pd

    from fpl_engine.research import SEASONS

    output = {}
    for season, end in SEASONS.items():
        transitions = []
        coverage = defaultdict(int)
        previous = {}
        for week in range(1, end + 1):
            directory = root / season / "By Gameweek" / f"GW{week}"
            players = pd.read_csv(directory / "players.csv", usecols=["player_code", "player_id", "position"])
            stats = pd.read_csv(directory / "player_gameweek_stats.csv",
                                usecols=["id", "status", *ORDER_FIELDS])
            rows = players.merge(stats, left_on="player_id", right_on="id", validate="one_to_one")
            current = {}
            for row in rows.to_dict(orient="records"):
                code = int(row["player_code"])
                current[code] = row
                before = previous.get(code)
                if before is None:
                    continue
                for key in ("position", "status", *ORDER_FIELDS):
                    first, later = before[key], row[key]
                    # Missing order does not distinguish non-assignment from missing publication.
                    if pd.isna(first) or pd.isna(later):
                        continue
                    coverage[key] += 1
                    if first != later:
                        transitions.append({"week": week, "player_code": code, "field": key,
                                            "old": first, "new": later})
            previous = current
        output[season] = {
            "comparable_pairs": dict(coverage),
            "changed_pairs": dict(Counter(row["field"] for row in transitions)),
            "position_changes": [row for row in transitions if row["field"] == "position"],
        }
    return {"classification": "Retrospective archive field changes; publication and tactical roles unverified",
            "seasons": output}


if __name__ == "__main__":
    main()
