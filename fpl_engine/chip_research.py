"""Matched-state joint chip and squad sensitivity for the observed 2026/27 window."""

import argparse
import json
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import add_rates, score_decision
from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState
from fpl_engine.forecast import Forecast, Player
from fpl_engine.planning import plan_chips, plan_sequence
from fpl_engine.research import dataset
from fpl_engine.transfers import draft_squad


def run(data_path, profile_path, output):
    output.mkdir(parents=True, exist_ok=True)
    profile = json.loads(profile_path.read_bytes())
    chip_rules = profile["chips"]
    rules = ChipRules(
        tuple(Allowance(Chip(row["chip"]), row["first_week"], row["last_week"], row["count"])
              for row in chip_rules["allowances"]),
        chip_rules["preserve_saved_transfers"], chip_rules["free_hit_min_gap"],
    )
    policies = ("free_no_chips", "separate_scoring_chips", "joint_scoring_chips")
    ledger = dict.fromkeys(policies, ChipState())
    state = None
    results = []
    weeks = (9, 10, 11)
    with threadpool_limits(limits=2):
        data = dataset(data_path)
        local = data[data.season == "2026-2027"]
        for week in weeks:
            target = local[local.week == week].copy()
            origin = target.deadline.iloc[0]
            history = local[(local.deadline < origin) & (local.label_proxy < origin) & local.points.notna()]
            add_rates(target, history)
            target = target.set_index("id", drop=False)
            length = min(3, weeks[-1] - week + 1)
            forecasts = tuple(Forecast(Player(row.id, row.club, row.role, row.price),
                                       (row.recent5,) * length) for row in target.itertuples())
            if state is None:
                initial = draft_squad(forecasts, 1000)
                state = dict.fromkeys(policies, initial)
            for policy in policies:
                if policy == "free_no_chips":
                    choice = plan_sequence(forecasts, state[policy], length, free_only=True, beam_width=1).weeks[0]
                    chip, schedule = None, ()
                    state[policy] = choice.state
                else:
                    plan = plan_chips(
                        forecasts, state[policy], week, length, rules=rules, inventory=ledger[policy],
                        beam_width=1, allocation_weeks=length, free_only=True,
                        joint_lineup=policy == "joint_scoring_chips",
                    )
                    choice, chip, schedule = plan.first.transfer, plan.first.chip, plan.schedule
                    state[policy], ledger[policy] = plan.first.carried, plan.first.inventory
                scores = score_decision(target, target.recent5, choice, "top", choice.hit_points, chip=chip)
                results.append({"week": week, "policy": policy, "chip": chip,
                                "planned_chips": json.dumps(schedule), "gross": scores.points + choice.hit_points,
                                "hits": choice.hit_points, "net": scores.points,
                                "transfers": len(choice.incoming), "captain_bonus": scores.captain_bonus})
    report = pd.DataFrame(results)
    report.to_csv(output / "weeks.csv", index=False)
    totals = report.groupby("policy")[["gross", "hits", "net", "transfers", "captain_bonus"]].sum()
    totals.to_csv(output / "summary.csv")
    print(totals.to_string())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.data, args.profile, args.output)


if __name__ == "__main__":
    main()
