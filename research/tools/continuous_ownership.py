"""Continuous decision scenario using the predeclared incremental formulas."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import SOURCE_COMMIT, archive_rows
from fpl_engine.forecast import Forecast, Player
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import NoLegalPlan, draft_squad, optimize
from research.tools.incremental_decisions import evaluate


class Ownership:
    def __init__(self):
        self.states = {}
        self.initial = None

    def __call__(self, contenders, actual, policies):
        policies = {key: value for key, value in policies.items() if key != "recent_points"}
        players = [Player(p.id, p.club, p.role, p.price) for p in contenders.itertuples()]

        def forecasts(points):
            return tuple(Forecast(player, (points[player.player_id],)) for player in players)

        if self.initial is None:
            self.initial = draft_squad(forecasts(policies["recent_five"]), 1000)
            self.states = dict.fromkeys(policies, self.initial)
        candidate_states, reports, failures = {}, {}, {}
        for name, points in policies.items():
            state = self.states[name]
            missing_owned = sorted(set(dict(state.purchase_prices)) - set(contenders.index))
            if missing_owned:
                failures[name] = {"missing_owned": missing_owned}
                continue
            try:
                choice = optimize(forecasts(points), state, 1, free_transfer_cap=2, hit_cost=4,
                                  max_transfers=state.free_transfers + 1)
            except NoLegalPlan:
                failures[name] = {"reason": "no_legal_plan"}
                continue
            squad = dict(choice.state.purchase_prices)
            missing_labels = sorted(squad.keys() - set(actual.index))
            if missing_labels:
                failures[name] = {"missing_outcomes": missing_labels}
                continue
            starters, = choice.weekly_lineups
            bench = tuple(sorted(squad.keys() - set(starters), key=lambda p: (-points[p], p)))
            captain, vice = sorted(starters, key=lambda p: (-points[p], p))[:2]
            outcomes = {p: Outcome(contenders.loc[p, "role"], int(actual.loc[p, "points"]),
                                   bool(actual.loc[p, "appeared"])) for p in squad}
            score = settle(starters, bench, captain, vice, outcomes, hit_points=choice.hit_points)
            reports[name] = {"net": score.points, "hits": choice.hit_points, "captain_bonus": score.captain_bonus,
                             "captain": captain, "vice": vice, "autosubs": score.substitutions,
                             "incoming": choice.incoming, "outgoing": choice.outgoing,
                             "free_in": state.free_transfers, "free_out": choice.state.free_transfers,
                             "bank_in": state.bank_tenths, "bank_out": choice.state.bank_tenths,
                             "squad": sorted(squad.items()), "chip": None}
            candidate_states[name] = choice.state
        if failures:
            return {"status": "common_stop", "failures": failures}
        self.states = candidate_states
        return reports


def run(path):
    raw = pd.read_csv(path)
    raw = raw[raw.position.isin(("GK", "DEF", "MID", "FWD"))]
    participants = set(raw.team)
    manager = Ownership()
    result = []
    with threadpool_limits(limits=1):
        rows = archive_rows(path)
        for week in range(13, 18):
            report = evaluate(rows, raw, week, decision_rule=manager)
            counts = raw[raw.GW == week].groupby("team").fixture.nunique()
            report["calendar"] = {
                "double_clubs": sorted(counts[counts > 1].index),
                "clubs_without_retained_match_rows": sorted(participants - set(counts.index)),
            }
            result.append(report)
            if report["decision"].get("status") == "common_stop":
                break
    settled = [week["decision"] for week in result if "status" not in week["decision"]]
    return {"classification": "Continuous ownership retrospective calendar scenario; no chips",
            "source_revision": SOURCE_COMMIT, "sha256": sha256(path.read_bytes()).hexdigest(),
            "initial": {"squad": manager.initial.purchase_prices, "bank": manager.initial.bank_tenths,
                        "free_transfers": manager.initial.free_transfers},
            "weeks": result, "net": {name: sum(week[name]["net"] for week in settled)
                                     for name in manager.states}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    print(json.dumps(run(parser.parse_args().csv), indent=2))
