"""Audit pinned StatsBomb international event and lineup coverage."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from fpl_engine.statsbomb_duels import linked_tackles


def audit(match_id, payloads, receipts):
    for name, raw in payloads.items():
        if receipts[name]["http"] != 200 or sha256(raw).hexdigest() != receipts[name]["sha256"]:
            raise ValueError(f"International source receipt mismatch for {name}")
    match, = [row for row in json.loads(payloads["matches"]) if row["match_id"] == match_id]
    lineups = json.loads(payloads["lineups"])
    events = json.loads(payloads["events"])
    sides = [match[field] for field in ("home_team", "away_team")]
    team_names = {side["home_team_name"] if "home_team_name" in side else side["away_team_name"]
                  for side in sides}
    if {team["team_name"] for team in lineups} != team_names:
        raise ValueError("International lineup teams do not match the fixture")
    players = {row["player_id"] for team in lineups for row in team["lineup"]}
    indexed = {event["id"]: event for event in events}
    duels = list(linked_tackles(events))
    if any(indexed[event]["player"]["id"] not in players for pair in duels for event in pair):
        raise ValueError("Linked event player is absent from the retained lineups")
    coverage = {}
    for team in lineups:
        positions = [row["positions"] for row in team["lineup"] if row["positions"]]
        reasons = Counter(stint[0]["start_reason"] for stint in positions)
        coverage[team["team_name"]] = {
            "roster": len(team["lineup"]), "players_with_timed_positions": len(positions),
            "first_stint_start_reason": dict(reasons),
            "timed_position_stints": sum(map(len, positions)),
        }
    return {"classification": "StatsBomb Open Data source coverage, provider identities only",
            "match_id": match_id, "match_date": match["match_date"], "teams": sorted(team_names),
            "match_managers": [manager for side in sides for manager in side["managers"]],
            "events": len(events), "verified_provider_event_pairs": len(duels),
            "linked_event_ids": duels, "selection_coverage": coverage, "receipts": receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match_id", type=int)
    for name in ("matches", "lineups", "events", "receipts"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    payloads = {key: getattr(args, key).read_bytes() for key in ("matches", "lineups", "events")}
    print(json.dumps(audit(args.match_id, payloads, json.loads(args.receipts.read_bytes())), indent=2))
