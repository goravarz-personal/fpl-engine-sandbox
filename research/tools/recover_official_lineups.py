"""Collect dated official lineups for bounded retrospective recovery."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from itertools import chain
import json
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ENDPOINT = "https://sdp-prem-prod.premier-league-prod.pulselive.com/api/v3/matches/{code}/lineups"


def extract(payload, players):
    result = {}
    starters = set()
    for side in ("home_team", "away_team"):
        team = payload[side]
        formation = team["formation"]
        lineup = tuple(chain.from_iterable(formation["lineup"]))
        codes = {str(player["id"]) for player in team["players"]}
        team_code = int(team["teamId"])
        if (
            len(lineup) != 11 or len(set(lineup)) != 11
            or not set(lineup) <= codes or starters.intersection(lineup)
            or int(formation["teamId"]) != team_code
        ):
            raise ValueError(f"Inconsistent {side} lineup")
        starters.update(lineup)
        manager_ids = [int(manager["id"]) for manager in team["managers"]
                       if manager["type"] == "Manager"]
        result[side] = {
            "provider_team": team_code,
            "fpl_starters": [players.get(int(code)) for code in lineup],
            "unmapped_starters": [int(code) for code in lineup if int(code) not in players],
            "formation_lines": [len(line) for line in formation["lineup"]],
            "manager_ids": manager_ids,
        }
    if result["home_team"]["provider_team"] == result["away_team"]["provider_team"]:
        raise ValueError("Duplicate team identity")
    return result


def collect(fixtures_csv, players_csv, teams_csv, cache, through_week, limit):
    cache.mkdir(parents=True, exist_ok=True)
    with players_csv.open(newline="") as stream:
        players = {}
        for row in csv.DictReader(stream):
            code, element = int(row["code"]), int(row["id"])
            if code in players and players[code] != element:
                raise ValueError(f"Ambiguous FPL player code {code}")
            players[code] = element
    with teams_csv.open(newline="") as stream:
        team_codes = {int(row["id"]): int(row["code"]) for row in csv.DictReader(stream)}
    with fixtures_csv.open(newline="") as stream:
        fixtures = [row for row in csv.DictReader(stream)
                    if row["event"] and int(row["event"]) <= through_week and row["finished"] == "True"]
    records = []
    requests = 0
    for fixture in fixtures:
        code = int(fixture["code"])
        url = ENDPOINT.format(code=code)
        receipt_file = cache / f"{code}.json"
        if receipt_file.exists():
            cache_entry = json.loads(receipt_file.read_bytes())
            raw = bytes.fromhex(cache_entry["raw_hex"])
            receipt = cache_entry["receipt"]
            if receipt["url"] != url or receipt["sha256"] != sha256(raw).hexdigest():
                raise ValueError(f"Invalid cached receipt for {code}")
        elif requests < limit:
            if requests:
                sleep(1)
            requests += 1
            try:
                request = Request(url, headers={"Accept": "application/json"})
                with urlopen(request, timeout=20) as response:
                    raw = response.read(1_000_001)
                    if response.status != 200 or len(raw) > 1_000_000:
                        raise ValueError(f"Unexpected HTTP response for {code}")
            except (HTTPError, URLError) as error:
                records.append({"fixture": int(fixture["id"]), "url": url,
                                "captured_at": datetime.now(timezone.utc).isoformat(),
                                "http": getattr(error, "code", None), "error": str(error)})
                if getattr(error, "code", None) in (401, 403, 429, None):
                    break
                continue
            receipt = {"url": url, "captured_at": datetime.now(timezone.utc).isoformat(),
                       "http": 200, "sha256": sha256(raw).hexdigest()}
            with receipt_file.open("x") as stream:
                json.dump({"raw_hex": raw.hex(), "receipt": receipt}, stream)
        else:
            continue
        try:
            teams = extract(json.loads(raw), players)
            if (teams["home_team"]["provider_team"] != team_codes[int(fixture["team_h"])]
                    or teams["away_team"]["provider_team"] != team_codes[int(fixture["team_a"])]):
                raise ValueError("Provider teams disagree with FPL fixture")
        except (KeyError, TypeError, ValueError) as error:
            teams = {"invalid": str(error)}
        records.append({"fixture": int(fixture["id"]), "event": int(fixture["event"]),
                        "match_code": code, "kickoff": fixture["kickoff_time"], **receipt, "teams": teams})
    return {"classification": "Current receipts of historical results for retrospective inspection",
            "source_sha256": {path.name: sha256(path.read_bytes()).hexdigest()
                              for path in (fixtures_csv, players_csv, teams_csv)},
            "expected_fixtures": len(fixtures), "requested_this_run": requests, "records": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("players", type=Path)
    parser.add_argument("teams", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--through-week", type=int, default=5)
    parser.add_argument("--limit", type=int, default=12, choices=range(1, 21), metavar="1–20")
    args = parser.parse_args()
    print(json.dumps(collect(args.fixtures, args.players, args.teams, args.cache, args.through_week, args.limit), indent=2))
