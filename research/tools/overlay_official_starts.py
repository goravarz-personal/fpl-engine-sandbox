"""Construct a separate retrospective starts archive from checked lineup receipts."""
import argparse
from datetime import datetime
import json
from pathlib import Path

import pandas as pd


def overlay(raw, receipts, through):
    if raw.duplicated(["fixture", "element"]).any():
        raise ValueError("Archive contains duplicate player–fixture identities")
    selected = raw.loc[raw.GW <= through].copy()
    expected = set(selected.fixture)
    joined = set()
    selected["starts"] = 0
    for record in receipts["records"]:
        if record.get("event", through + 1) > through:
            continue
        fixture = record["fixture"]
        captured = datetime.fromisoformat(record["captured_at"])
        if (fixture not in expected or fixture in joined or record["http"] != 200
                or captured.utcoffset() is None or len(record["sha256"]) != 64):
            raise ValueError(f"Invalid receipt for fixture {fixture}")
        teams = record["teams"]
        if set(teams) != {"home_team", "away_team"}:
            raise ValueError(f"Missing checked teams for fixture {fixture}")
        starters = {player for team in teams.values() for player in team["fpl_starters"]}
        if len(starters) != 22 or None in starters:
            raise ValueError(f"Unmapped starting lineup for fixture {fixture}")
        start_rows = selected.fixture.eq(fixture) & selected.element.isin(starters)
        if start_rows.sum() != 22 or (selected.loc[start_rows, "minutes"] <= 0).any():
            raise ValueError(f"Lineup conflicts with archive for fixture {fixture}")
        if not selected.loc[start_rows, "GW"].eq(record["event"]).all():
            raise ValueError(f"FPL event conflicts for fixture {fixture}")
        selected.loc[start_rows, "starts"] = 1
        joined.add(fixture)
    if expected != joined:
        raise ValueError(f"Uncovered archive fixtures {sorted(expected - joined)}")
    return selected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--through", type=int, required=True)
    args = parser.parse_args()
    repaired = overlay(pd.read_csv(args.archive), json.loads(args.receipts.read_bytes()), args.through)
    with args.output.open("x") as stream:
        repaired.to_csv(stream, index=False)
