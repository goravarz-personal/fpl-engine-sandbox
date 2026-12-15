"""Compare chip-now and chip-later branches using two archived deadline markets."""

from dataclasses import asdict
import json
from pathlib import Path

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from fpl_engine.scoring import settle
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.compare_deadline_replans import carry


def carry_decision(settings, decision, week):
    carried = carry(settings, decision, week + 1)
    carried["bank_tenths"] = decision["carried_bank_tenths"]
    if decision["chip"] == "wildcard":
        carried["played_chips"] = [*settings["played_chips"], [week, "wildcard"]]
    return carried


def compare(earlier, later, settings, rules):
    start, start_receipts = earlier
    follow, follow_receipts = later
    if (start.season != follow.season or follow.week != start.week + 1
            or not before_deadline(start.deadline, follow.players_captured_at)
            or not before_deadline(start.deadline, follow.fixtures_captured_at)):
        raise ValueError("A consecutive fresh official market is required")
    first = advise(start, start_receipts, settings, rules, club_games=3, compare_chips=True)
    scenarios = {}
    for opening in ("ordinary", "wildcard"):
        move = (first["alternatives"]["immediate_free"] if opening == "ordinary"
                else first["chip_scenarios"]["wildcard"])
        state = carry_decision(settings, move, start.week)
        second = advise(follow, follow_receipts, state, rules, club_games=3, compare_chips=True)
        options = {"ordinary": second["alternatives"]["immediate_free"]}
        if "wildcard" in second["chip_scenarios"]:
            options["wildcard"] = second["chip_scenarios"]["wildcard"]
        for ending, action in options.items():
            scenarios[f"{opening}_then_{ending}"] = {
                "first": move, "next_deadline_resources": state, "second": action,
                "projected_net_total": move["expected_net"] + action["expected_net"],
            }
    return {"classification": "Two archived nowcasts, not an ex-ante or realized multiweek result",
            "source_sha256": [SHA13, SHA14], "scenarios": scenarios}


def score_first_deadline(report, snapshot, checked_receipts):
    """Score retrospective first-week choices with explicit missing-outcome guards."""
    actual = checked_fixture_outcomes(snapshot, checked_receipts)
    scored = {}
    for name, branch in report["scenarios"].items():
        row = branch["first"]
        squad = set(row["xi"]) | set(row["bench"])
        missing = squad - actual.players.keys()
        if missing:
            scored[name] = {"missing_players": {pid: actual.excluded.get(pid) for pid in sorted(missing)}}
            continue
        score = settle(tuple(row["xi"]), tuple(row["bench"]), row["captain"], row["vice"],
                       actual.players, hit_points=row["hits"])
        scored[name] = asdict(score)
    return scored


def run():
    settings = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    rules = json.loads(Path("configs/official-2026-27.json").read_bytes())
    return compare(read_input_archive(GW13, SHA13), read_input_archive(GW14, SHA14),
                   settings | {"current_gameweek": 13}, rules)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
