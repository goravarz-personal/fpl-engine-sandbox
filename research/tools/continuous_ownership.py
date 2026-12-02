"""Continuous decision scenario using the predeclared incremental formulas."""
import argparse
import json
from hashlib import sha256
from collections import Counter
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.additional_seasons import SOURCE_COMMIT, archive_rows
from fpl_engine.calendar_semantics import complete_final_calendar
from fpl_engine.forecast import Forecast, Player
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import NoLegalPlan, SquadState, draft_squad, optimize
from research.tools.incremental_decisions import InsufficientUsageLabels, evaluate


class Ownership:
    def __init__(self, free_cap=2, calendar=None, *, budget=1000, opening_free=1,
                 opening_policy="projected", paid_allowance=1, requested_policies=None):
        self.free_cap = free_cap
        self.calendar = calendar
        self.budget = budget
        self.opening_free = opening_free
        self.opening_policy = opening_policy
        self.paid_allowance = paid_allowance
        self.requested_policies = requested_policies or ("recent_five", "usage_blend", "midfield_opponent")
        self.acquired = {}
        self.states = {}
        self.initial = None
        self.week = None

    def __call__(self, contenders, actual, policies):
        policies = {key: value for key, value in policies.items() if key in self.requested_policies}
        structural_blanks = set()
        if self.calendar is not None:
            week = self.week
            blank_forecasts = {
                p.id for p in contenders.itertuples()
                if p.team_name in self.calendar and week not in self.calendar[p.team_name]
            }
            structural_blanks = blank_forecasts - set(actual.index)
            policies = {key: {p: (0 if p in blank_forecasts else value) for p, value in model.items()}
                        for key, model in policies.items()}
        players = [Player(p.id, p.club, p.role, p.price) for p in contenders.itertuples()]

        def forecasts(points):
            return tuple(Forecast(player, (points[player.player_id],)) for player in players)

        if self.initial is None:
            draft = draft_squad(forecasts(policies["recent_five"]), self.budget, policy=self.opening_policy)
            self.initial = SquadState(draft.purchase_prices, draft.bank_tenths, self.opening_free)
            self.states = dict.fromkeys(policies, self.initial)
            self.acquired = {name: {} for name in policies}
        candidate_states, reports, failures, acquisitions = {}, {}, {}, {}
        for name, points in policies.items():
            state = self.states[name]
            missing_owned = sorted(set(dict(state.purchase_prices)) - set(contenders.index))
            if missing_owned:
                failures[name] = {"missing_owned": missing_owned}
                continue
            try:
                choice = optimize(forecasts(points), state, 1, free_transfer_cap=self.free_cap, hit_cost=4,
                                  max_transfers=state.free_transfers + self.paid_allowance)
            except NoLegalPlan:
                failures[name] = {"reason": "no_legal_plan"}
                continue
            squad = dict(choice.state.purchase_prices)
            missing_labels = sorted(squad.keys() - set(actual.index) - structural_blanks)
            if missing_labels:
                failures[name] = {"missing_outcomes": missing_labels}
                continue
            starters, = choice.weekly_lineups
            bench = tuple(sorted(squad.keys() - set(starters), key=lambda p: (-points[p], p)))
            captain, vice = sorted(starters, key=lambda p: (-points[p], p))[:2]
            outcomes = {
                p: Outcome(contenders.loc[p, "role"], 0, False) if p in structural_blanks
                else Outcome(contenders.loc[p, "role"], int(actual.loc[p, "points"]),
                             bool(actual.loc[p, "appeared"]))
                for p in squad
            }
            score = settle(starters, bench, captain, vice, outcomes, hit_points=choice.hit_points)
            raw_xi = sum(outcomes[p].points for p in starters)
            old_acquisitions = self.acquired[name]
            ownership = {p: self.week if p in choice.incoming else old_acquisitions.get(p)
                         for p in squad}
            cohorts = Counter()
            for p in score.lineup:
                category = "new" if p in choice.incoming else "past_acquisition" if ownership[p] else "opening"
                cohorts[category] += outcomes[p].points
            acquisitions[name] = ownership
            reports[name] = {"net": score.points, "hits": choice.hit_points, "captain_bonus": score.captain_bonus,
                             "captain": captain, "vice": vice, "autosubs": score.substitutions,
                             "incoming": choice.incoming, "outgoing": choice.outgoing,
                             "free_in": state.free_transfers, "free_out": choice.state.free_transfers,
                             "bank_in": state.bank_tenths, "bank_out": choice.state.bank_tenths,
                             "squad": sorted(squad.items()), "chip": None,
                             "starters": starters, "bench": bench, "scoring_xi": score.lineup,
                             "original_xi_points": raw_xi,
                             "autosub_delta": score.points + choice.hit_points - score.captain_bonus - raw_xi,
                             "base_points_by_ownership": {key: int(cohorts[key]) for key in
                                                          ("opening", "past_acquisition", "new")},
                             "acquisition_week": ownership, "confirmed_blank_players": sorted(squad.keys() & structural_blanks)}
            candidate_states[name] = choice.state
        if failures:
            return {"status": "common_stop", "failures": failures}
        self.states = candidate_states
        self.acquired = acquisitions
        return reports


def load_calendar(fixtures_path, teams_path):
    clubs = pd.read_csv(teams_path)
    fixtures = pd.read_csv(fixtures_path)
    teams = dict(zip(clubs.id, clubs.name))
    return complete_final_calendar(teams, fixtures.to_dict("records"))

def retained_candidates(previous, history, week, calendar):
    latest = history.sort_values("week").drop_duplicates("id", keep="last")
    blank_clubs = {club for club, rounds in calendar.items() if week - 1 not in rounds}
    retained = latest[~latest.id.isin(previous.id) & latest.team_name.isin(blank_clubs)]
    return pd.concat([previous, retained], ignore_index=True)


def run(path, *, first=13, last=17, free_cap=2, calendar_files=None, stale_price=False,
        ownership_options=None):
    raw = pd.read_csv(path)
    raw = raw[raw.position.isin(("GK", "DEF", "MID", "FWD"))]
    participants = set(raw.team)
    calendar = load_calendar(*calendar_files) if calendar_files else None
    if stale_price and calendar is None:
        raise ValueError("Stale-price carry requires a verified final calendar")
    manager = Ownership(free_cap, calendar, **(ownership_options or {}))
    result = []
    with threadpool_limits(limits=1):
        rows = archive_rows(path)
        for week in range(first, last + 1):
            try:
                if not (rows.week == week).any() or not (rows.week == week - 1).any():
                    raise InsufficientUsageLabels("Missing current or prior archived round")
                manager.week = week
                carry = (lambda prior, earlier, origin: retained_candidates(prior, earlier, origin, calendar)
                         ) if stale_price else None
                report = evaluate(rows, raw, week, decision_rule=manager, candidate_rule=carry)
            except InsufficientUsageLabels as error:
                result.append({"week": week, "decision": {"status": "common_stop", "reason": str(error)}})
                break
            counts = raw[raw.GW == week].groupby("team").fixture.nunique()
            report["calendar"] = {
                "double_clubs": sorted(counts[counts > 1].index),
                "clubs_without_retained_match_rows": sorted(participants - set(counts.index)),
            }
            if calendar is not None:
                report["calendar"]["confirmed_blank_clubs"] = sorted(club for club, rounds in calendar.items()
                                                                      if week not in rounds)
                report["calendar"]["confirmed_double_clubs"] = sorted(club for club, rounds in calendar.items()
                                                                       if rounds[week] > 1)
            result.append(report)
            if report["decision"].get("status") == "common_stop":
                break
    settled = [week["decision"] for week in result if "status" not in week["decision"]]
    return {"classification": "Continuous ownership retrospective calendar scenario; no chips",
            "source_revision": SOURCE_COMMIT, "sha256": sha256(path.read_bytes()).hexdigest(),
            "calendar_sha256": [sha256(file.read_bytes()).hexdigest() for file in calendar_files] if calendar_files else [],
            "initial": {"squad": manager.initial.purchase_prices, "bank": manager.initial.bank_tenths,
                        "free_transfers": manager.initial.free_transfers} if manager.initial is not None else None,
            **({"ownership_options": ownership_options} if ownership_options else {}),
            "stale_price_after_blank": stale_price, "settled_rounds": len(settled), "weeks": result, "net": {name: sum(week[name]["net"] for week in settled)
                                     for name in manager.states}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--first", type=int, default=13)
    parser.add_argument("--last", type=int, default=17)
    parser.add_argument("--free-cap", type=int, choices=(2, 5), default=2)
    parser.add_argument("--calendar-files", nargs=2, type=Path, metavar=("FIXTURES", "TEAMS"))
    parser.add_argument("--stale-price-after-blank", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.csv, first=args.first, last=args.last, free_cap=args.free_cap, calendar_files=args.calendar_files, stale_price=args.stale_price_after_blank), indent=2))
