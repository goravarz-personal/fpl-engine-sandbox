"""Audit whether the pinned Euro receipts can support cross-competition joins."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

MATCH_ID = 3943043
RECEIPT_PATH = Path("research/sources/international-context-euro2024-final.json")


def run(directory, *, download=False):
    reference = json.loads(RECEIPT_PATH.read_text())
    receipts = reference["receipts"]
    data = {}
    for name in ("matches", "lineups", "events"):
        path = directory / f"fpl-euro24-{name}.json"
        cached = path.exists()
        if cached:
            raw = path.read_bytes()
        elif download:
            with urlopen(receipts[name]["url"], timeout=20) as response:
                raw = response.read(4_000_001)
        else:
            raise FileNotFoundError(f"Missing source cache: {path}. Use --download to retrieve the pinned bytes")
        if receipts[name]["http"] != 200 or sha256(raw).hexdigest() != receipts[name]["sha256"]:
            raise ValueError("International source failed its pinned digest")
        if not cached:
            directory.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(raw)
        data[name] = json.loads(raw)
    match, = [row for row in data["matches"] if row["match_id"] == MATCH_ID]
    teams = {match["home_team"]["home_team_id"], match["away_team"]["away_team_id"]}
    if {row["team_id"] for row in data["lineups"]} != teams:
        raise ValueError("International lineup teams disagree with fixture")
    listed, starters, substitutes = set(), Counter(), Counter()
    for team in data["lineups"]:
        for row in team["lineup"]:
            player_id = row["player_id"]
            if player_id in listed:
                raise ValueError("International provider player is ambiguous")
            listed.add(player_id)
            if not row["positions"]:
                continue
            reason = row["positions"][0]["start_reason"]
            if reason == "Starting XI":
                starters[team["team_name"]] += 1
            elif reason.startswith("Substitution - On"):
                substitutes[team["team_name"]] += 1
            else:
                raise ValueError("First observed playing stint has unknown provenance")
    match_ends = {(row["minute"], row["second"]) for row in data["events"]
                  if row["type"]["name"] == "Half End" and row["period"] == 2}
    if len(match_ends) != 1:
        raise ValueError("International match end clock is ambiguous")
    latest = max(datetime.fromisoformat(row["received_at"]) for row in receipts.values())
    kickoff = datetime.fromisoformat(match["match_date"] + "T" + match["kick_off"])
    return {
        "classification": "Pinned international provider identity and positive stint audit",
        "fixture": MATCH_ID,
        "observed_receipt_at": latest.isoformat(),
        "provider_kickoff": kickoff.isoformat(),
        "provider_kickoff_has_offset": kickoff.utcoffset() is not None,
        "provider_final_match_clock": list(next(iter(match_ends))),
        "unique_listed_players": len(listed),
        "named_starters": dict(starters),
        "named_substitutes_who_played": dict(substitutes),
        "unobserved_playing_stints": len(listed) - sum(starters.values()) - sum(substitutes.values()),
        "admitted_fpl_workload_rows": 0,
        "blockers": ["No explicit UTC offset for the fixture kickoff in the retained provider index",
                     "No independent provider-to-FPL player bridge for a deadline market",
                     "Receipt timestamps do not establish 2024 predeadline availability"],
        "source_digests": {name: row["sha256"] for name, row in receipts.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path("/tmp"))
    parser.add_argument("--download", action="store_true", help="Retrieve missing digest-pinned sources from StatsBomb")
    args = parser.parse_args()
    if args.download and args.directory.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Use a source cache outside the repository")
    print(json.dumps(run(args.directory, download=args.download), sort_keys=True, separators=(",", ":")))
