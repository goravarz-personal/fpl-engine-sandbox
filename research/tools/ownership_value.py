"""Value retained hypothetical squads under the original archived market scenario."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from fpl_engine.additional_seasons import archive_rows
from fpl_engine.transfers import sale_price
from research.tools.continuous_ownership import load_calendar, retained_candidates
from research.tools.incremental_decisions import historical


def valued_decisions(csv, evidence, fixtures, teams):
    if sha256(csv.read_bytes()).hexdigest() != evidence["sha256"] or [
        sha256(file.read_bytes()).hexdigest() for file in (fixtures, teams)
    ] != evidence["calendar_sha256"]:
        raise ValueError("Source bytes disagree with replay")
    rows = archive_rows(csv)
    calendar = load_calendar(fixtures, teams)
    result = []
    for item in evidence["weeks"]:
        if item["decision"].get("status") == "common_stop":
            continue
        week = item["week"]
        earlier = historical(rows, rows[rows.week == week].iloc[0])
        candidates = earlier[earlier.week == week - 1]
        if evidence["stale_price_after_blank"]:
            candidates = retained_candidates(candidates, earlier, week, calendar)
        market = dict(zip(candidates.id, candidates.price))
        result.append({"week": week, "values": {
            policy: {"bank": decision["bank_out"],
                     "market_with_bank": decision["bank_out"] + sum(market[p] for p, _ in decision["squad"]),
                     "liquidation_with_bank": decision["bank_out"] +
                     sum(sale_price(paid, market[p]) for p, paid in decision["squad"]),
                     "bench_price": sum(market[p] for p in decision["bench"])}
            for policy, decision in item["decision"].items()
        }})
    return {"classification": "Archive price scenario, currency in tenths of a million pounds",
            "initial_total": evidence.get("ownership_options", {}).get("budget", 1000), "weeks": result}


def run(csv, evidence_path, fixtures, teams):
    return valued_decisions(csv, json.loads(evidence_path.read_bytes()), fixtures, teams)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("csv", "evidence", "fixtures", "teams"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**{k if k != "evidence" else "evidence_path": v
                           for k, v in vars(parser.parse_args()).items()}), indent=2))
