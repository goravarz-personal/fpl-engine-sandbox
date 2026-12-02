"""Run the predeclared two-round sensitivity with archived official prices."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import archive_rows
from fpl_engine.archived_bootstrap import archived_prices
from research.tools.continuous_ownership import Ownership, load_calendar
from research.tools.incremental_decisions import evaluate


POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def registered_candidates(history, payload, prices, teams):
    by_id = {player["id"]: player for player in payload["elements"]}
    latest = history.sort_values("week").drop_duplicates("id", keep="last")
    latest = latest[latest.id.isin(prices)].copy()
    players = latest.id.map(by_id)
    latest["price"] = latest.id.map(prices)
    latest["role"] = players.map(lambda p: POSITIONS.get(p["element_type"]))
    latest["club"] = players.map(lambda p: p["team"])
    latest["team_name"] = latest.club.map(teams)
    if latest[["role", "team_name"]].isna().any().any():
        raise ValueError("Archived player identity lacks matching club or role")
    return latest


def run(archive, fixtures, teams_path, evidence):
    raw = pd.read_csv(archive)
    raw = raw[raw.position.isin(POSITIONS.values())]
    rows = archive_rows(archive)
    team_rows = pd.read_csv(teams_path)
    teams = dict(zip(team_rows.id, team_rows.name))
    calendar = load_calendar(fixtures, teams_path)
    options = {"budget": 1000, "opening_free": 1, "paid_allowance": 0,
               "requested_policies": ("recent_five", "midfield_opponent")}
    owner = Ownership(2, calendar, **options)
    cdx = json.loads((evidence / "bootstrap-cdx.json").read_bytes())
    receipts = json.loads((evidence / "receipts.json").read_bytes())
    rounds = []
    captured = {}
    for week in (29, 30):
        receipt = max((r for r in receipts if r["week"] == week), key=lambda r: r["memento"])
        stamp = receipt["source_url"].split("/")[4].removesuffix("id_")
        blob = (evidence / f"bootstrap-{stamp}.json.gz").read_bytes()
        origin, deadline, prices = archived_prices(blob, receipt, cdx, week)
        data = json.loads(gzip.decompress(blob))
        captured[week] = {"sha256": receipt["sha256"], "origin": origin.isoformat(),
                          "deadline": deadline.isoformat(), "registered": len(prices)}
        owner.week = week

        def candidates(_, earlier, _week):
            return registered_candidates(earlier, data, prices, teams)

        with threadpool_limits(limits=1):
            row = evaluate(rows, raw, week, decision_rule=owner, candidate_rule=candidates,
                           prediction_origin=origin)
        rounds.append(row)
        if "status" in row["decision"]:
            break
    settled = [item["decision"] for item in rounds if "status" not in item["decision"]]
    return {"classification": "Retrospective final-calendar sensitivity with verified bootstrap prices",
            "archive_sha256": sha256(archive.read_bytes()).hexdigest(),
            "calendar_sha256": [sha256(path.read_bytes()).hexdigest() for path in (fixtures, teams_path)],
            "captures": captured, "options": options, "settled_rounds": len(settled), "weeks": rounds,
            "net": {name: sum(w[name]["net"] for w in settled) for name in owner.states}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "fixtures", "teams_path", "evidence"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), indent=2))
