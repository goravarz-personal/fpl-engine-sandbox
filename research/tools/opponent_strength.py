"""Explore lagged venue, opponent attack/defence and role effects on archive rows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from fpl_engine.additional_seasons import SOURCE_COMMIT


def adjust(sum_delta, sample_count, *, prior=10, minimum=2):
    return sum_delta / (sample_count + prior) if sample_count >= minimum else 0


def evaluate(raw, week):
    target = raw[raw.GW == week]
    deadline_proxy = target.kickoff.min() - pd.Timedelta(minutes=90)
    latest = raw.groupby("GW").kickoff.transform("max")
    past = raw[(raw.GW < week) & (latest + pd.Timedelta(hours=3) < deadline_proxy)].copy()
    recent = past.sort_values(["kickoff", "fixture"]).groupby("element").tail(5)
    player_form = recent.groupby("element").total_points.mean()
    candidates = past[past.GW == week - 1].sort_values("kickoff").drop_duplicates("element", keep="last")
    positions = candidates.set_index("element").position
    target = target[target.element.isin(positions.index)]
    target = target.assign(baseline=target.element.map(player_form), position=target.element.map(positions))
    roles = past.groupby("position").total_points.mean()
    past["residual"] = past.total_points - past.position.map(roles)
    venue = past.groupby(["position", "was_home"]).residual.agg(["sum", "count"])
    role_by_fixture = past.groupby(["position", "opponent_team", "fixture"]).residual.mean()
    role_opponent = role_by_fixture.groupby(level=[0, 1]).agg(["sum", "size"])
    player_opponent = past.groupby(["element", "opponent_team"]).total_points.agg(["sum", "count"])
    player_mean = past.groupby("element").total_points.mean()

    # A row's opponent goals scored and conceded derive from already finished scores.
    match = past.drop_duplicates(["fixture", "opponent_team"]).copy()
    match["opp_attack"] = match.team_a_score.where(match.was_home, match.team_h_score)
    match["opp_defence"] = match.team_h_score.where(match.was_home, match.team_a_score)
    team = match.groupby("opponent_team")[["opp_attack", "opp_defence"]].agg(["sum", "count"])
    league_goal = match.opp_attack.mean()
    projections, support = [], 0
    for row in target.itertuples():
        key = row.position, row.opponent_team
        v = venue.loc[row.position, row.was_home]
        home = adjust(v["sum"], v["count"], prior=100, minimum=20)
        matchup = role_opponent.loc[key] if key in role_opponent.index else {"sum": 0, "size": 0}
        role_delta = adjust(matchup["sum"], matchup["size"])
        history = player_opponent.loc[(row.element, row.opponent_team)] if (row.element, row.opponent_team) in player_opponent.index else None
        player_delta = 0
        if history is not None and history["count"] >= 2:
            support += 1
            player_delta = adjust(history["sum"] - player_mean[row.element] * history["count"], history["count"])
        strengths = team.loc[row.opponent_team]
        feature = "opp_attack" if row.position in ("GK", "DEF") else "opp_defence"
        count = strengths[feature]["count"]
        delta = adjust(strengths[feature]["sum"] - count * league_goal, count)
        factor = -.3 if feature == "opp_attack" else .3
        projections.append((row.baseline, row.baseline + home,
                            row.baseline + home + factor * delta,
                            row.baseline + home + factor * delta + role_delta + player_delta))
    estimates = pd.DataFrame(projections, index=target.index,
                             columns=["recent_five", "venue", "team_strength", "full"])
    errors = estimates.sub(target.total_points, axis=0)
    return {"week": week, "rows": len(errors), "player_opponent_supported": support,
            "mae": errors.abs().mean().to_dict(), "rmse": errors.pow(2).mean().pow(.5).to_dict()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    path = parser.parse_args().csv
    raw = pd.read_csv(path)
    raw = raw[raw.position.isin(["GK", "DEF", "MID", "FWD"])].copy()
    raw["kickoff"] = pd.to_datetime(raw.kickoff_time, utc=True, format="mixed")
    print(json.dumps({"classification": "Exploratory 2023/24 final calendar and publication proxies",
                      "source_revision": SOURCE_COMMIT, "sha256": sha256(path.read_bytes()).hexdigest(),
                      "weeks": [evaluate(raw, week) for week in range(27, 31)]}, indent=2))
