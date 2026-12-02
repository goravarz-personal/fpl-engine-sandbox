"""Retrospective position-specific event opportunities on pinned archive rows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fpl_engine.additional_seasons import SOURCE_COMMIT

TARGETS = {"GK": ("saves", "clean_sheets"), "DEF": ("clean_sheets",),
           "MID": ("involvement", "expected_goal_involvements"), "FWD": ("goals_scored", "expected_goals")}


def assess(raw, week):
    target = raw[raw.GW == week]
    deadline = target.kickoff.min() - pd.Timedelta(minutes=90)
    earlier = raw[(raw.GW < week) & (raw.label_proxy < deadline)]
    roster = earlier[earlier.GW == week - 1].sort_values("kickoff").drop_duplicates("element", keep="last")
    target = target.merge(roster[["element", "team", "position"]], on=["element", "team"],
                          suffixes=("_retrospective", ""))
    prior = (earlier.sort_values(["kickoff", "fixture"])
             .groupby(["element", "team", "position"]).tail(5))
    report = {}
    leader = {"recent": [], "opponent": []}
    for role, events in TARGETS.items():
        past = earlier[earlier.position == role]
        subset = target[target.position == role].copy()
        keys = ["element", "team", "position"]
        columns = (*events, "high")
        old = prior[prior.position == role].groupby(keys)[list(columns)].mean().reset_index()
        subset = subset.merge(old, on=keys, suffixes=("", "_recent"))
        role_means = past[list(columns)].mean()
        group_keys = ["opponent_team", "was_home"]
        fixture_rates = past.groupby([*group_keys, "fixture"])[list(columns)].mean()
        rates = fixture_rates.groupby(group_keys)
        support = rates.size().rename("support")
        ratio = ((rates.sum() + 10 * role_means) / (support + 10).to_numpy()[:, None]).divide(
            role_means.replace(0, np.nan)).fillna(1)
        ratio.loc[support < 5, :] = 1
        ratio = ratio.add_suffix("_ratio").join(support).reset_index()
        subset = subset.merge(ratio, on=group_keys, how="left")
        metrics = {}
        for name in columns:
            base = subset[name + "_recent"]
            adjusted = base * subset[name + "_ratio"].fillna(1)
            if name in {"high", "clean_sheets"}:
                adjusted = adjusted.clip(0, 1)
            subset[name + "_opponent"] = adjusted
            loss = np.square if name in {"high", "clean_sheets"} else np.abs
            metrics[name] = {
                split: {"rows": int(mask.sum()),
                        "recent": float(loss(base[mask] - subset[name][mask]).mean()),
                        "opponent": float(loss(adjusted[mask] - subset[name][mask]).mean())}
                for split, mask in {"all": subset.element.notna(), "home": subset.was_home,
                                    "away": ~subset.was_home}.items() if mask.any()
            }
        for policy in leader:
            column = "high_recent" if policy == "recent" else "high_opponent"
            leader[policy].extend(zip(subset[column], subset.element, subset.total_points))
        report[role] = {"rows": len(subset), "supported": int((subset.support >= 5).sum()), "metrics": metrics}
    # Illustrative leading high-return rank on the matched fixture slate, not a squad captain transfer replay.
    captains = {}
    for policy, choices in leader.items():
        selected = sorted(choices, key=lambda pick: (-pick[0], pick[1]))[:5]
        captains[policy] = {"top_five_high_returns": sum(p[2] >= 7 for p in selected),
                            "top_ranked_points": int(selected[0][2]) if selected else None}
    return {"week": week, "position": report, "captain_upside_diagnostic": captains}


def run(paths):
    result = {}
    for path in paths:
        raw = pd.read_csv(path)
        raw = raw[raw.position.isin(TARGETS)].copy()
        raw["kickoff"] = pd.to_datetime(raw.kickoff_time, utc=True, format="mixed")
        raw["label_proxy"] = raw.groupby("GW").kickoff.transform("max") + pd.Timedelta(hours=3)
        raw["involvement"] = raw.goals_scored + raw.assists
        raw["high"] = (raw.total_points >= 7).astype(int)
        result[path.stem] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                             "weeks": [assess(raw, week) for week in range(20, 25)]}
    return {"classification": "Exploratory fixture scenario with later calendar and availability proxy",
            "source_revision": SOURCE_COMMIT, "seasons": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path, nargs="+")
    print(json.dumps(run(parser.parse_args().csv), indent=2))
