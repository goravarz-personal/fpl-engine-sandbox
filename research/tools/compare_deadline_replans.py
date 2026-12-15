"""Compare next-deadline action with fixed ownership under fresh legal inputs."""

import json
from pathlib import Path

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14


def carry(settings, decision, next_week):
    """Retain paid prices and publish the first decision's carried resources."""
    paid = dict(settings["purchase_prices"])
    for outgoing in decision["outgoing"]:
        del paid[outgoing["id"]]
    for incoming in decision["incoming"]:
        paid[incoming["id"]] = incoming["cost"]
    return {"current_gameweek": next_week, "purchase_prices": sorted(paid.items()),
            "bank_tenths": decision["bank_tenths"], "free_transfers": decision["next_free_transfers"],
            "played_chips": settings["played_chips"]}


def compare(first, second, settings, profile):
    start, first_receipts = first
    updated, updated_receipts = second
    if (start.season != updated.season or updated.week != start.week + 1
            or not before_deadline(start.deadline, updated.deadline)
            or not before_deadline(start.deadline, updated.players_captured_at)
            or not before_deadline(start.deadline, updated.fixtures_captured_at)):
        raise ValueError("Comparison requires a fresh consecutive official origin")
    a = advise(start, first_receipts, settings, profile)
    first_action = a["alternatives"][a["recommendation"]]
    carried = carry(settings, first_action, updated.week)
    b = advise(updated, updated_receipts, carried, profile)
    alternatives = b["alternatives"]
    hold, replan = alternatives["hold"], alternatives["rolling_free"]
    return {"start_week": start.week, "next_week": updated.week,
            "first_action": first_action, "common_second_state": carried,
            "fixed_second_ownership": hold, "fresh_rolling_policy": replan,
            "second_week_projected_net_difference": (
                replan["expected_net"] - hold["expected_net"]
                if replan["status"] == "feasible" and hold["status"] == "feasible" else None
            ), "classification": "Archived decision sensitivity under fresh prices; no realized policy result"}


def run():
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    return compare(read_input_archive(GW13, SHA13), read_input_archive(GW14, SHA14),
                   settings | {"current_gameweek": 13}, profile)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
