"""Exploratory migration replay with lagged eligibility and chronological holdout."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from fpl_engine.forecast import Forecast, Player
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import draft_squad, optimize

SEASONS = {"2025-2026": 38, "2026-2027": 12}
TRAIN_VALIDATION = range(2, 9)
HOLDOUT = range(9, 13)
EVENTS = ("expected_goals", "expected_assists", "expected_goals_conceded",
          "saves", "defensive_contribution", "bonus")
ROLES = {"Goalkeeper": "GK", "Defender": "DEF", "Midfielder": "MID", "Forward": "FWD"}
EVENT_TARGETS = ("goals_scored", "assists", "clean_sheets", "saves",
                 "defensive_contribution", "bonus")
M1 = ["points_mean", "role_GK", "role_DEF", "role_MID", "role_FWD"]
M2 = M1 + ["points_last", "minutes_mean", "minutes_last", "starts_mean"]
M3 = M2 + [f"{metric}_mean" for metric in EVENTS]
M4 = M3 + ["fixture_count", "home_share", "own_xg", "opp_xga", "opp_xg"]
M5 = M4 + ["opponent_points_prior"]
M9 = M5 + ["rest_hours", "matches_last_seven_days"]
VARIANTS = {
    "M1": M1, "M2": M2, "M3": M3, "M4": M4, "M5": M5, "M9": M9,
    "M9_without_rest": M5, "M9_without_club": [key for key in M9 if key != "opponent_points_prior"],
    "M9_without_underlying": [key for key in M9 if key not in set(M3) - set(M2)],
}


def frames(root, season, gw):
    directory = root / season / "By Gameweek" / f"GW{gw}"
    stats = pd.read_csv(directory / "player_gameweek_stats.csv")
    ids = pd.read_csv(directory / "players.csv")
    players = stats.merge(ids[["player_id", "team_code", "position"]], left_on="id",
                          right_on="player_id", validate="one_to_one")
    fixtures = pd.read_csv(directory / "fixtures.csv")
    fixtures = fixtures[fixtures.match_id.astype(str).str.contains("-prem-", regex=False)]
    fixtures = fixtures.drop_duplicates("match_id")
    fixtures = fixtures.assign(kickoff=pd.to_datetime(fixtures.kickoff_time, utc=True))
    return players, fixtures


def average(values):
    values = [value for value in values if pd.notna(value)]
    return float(np.mean(values)) if values else np.nan


def dataset(root):
    rows = []
    for season, last in SEASONS.items():
        deadlines = pd.read_csv(root / season / "gameweek_summaries.csv").set_index("id")
        past_players, past_teams, pending = defaultdict(list), defaultdict(list), []
        previous = None
        for gw in range(1, last + 1):
            deadline = pd.Timestamp(deadlines.loc[gw, "deadline_time"])
            players, fixtures = frames(root, season, gw)
            checked = bool(deadlines.loc[gw, "finished"]) and bool(deadlines.loc[gw, "data_checked"])
            completed = fixtures.kickoff.max() + pd.Timedelta(hours=3) if checked else pd.NaT
            club_games = defaultdict(list)
            for fixture in fixtures.itertuples():
                for side, other in (("home", "away"), ("away", "home")):
                    club = getattr(fixture, f"{side}_team")
                    club_games[club].append({
                        "opponent": getattr(fixture, f"{other}_team"), "home": int(side == "home"),
                        "kickoff": fixture.kickoff, "xg": getattr(fixture, f"{side}_expected_goals_xg"),
                        "xga": getattr(fixture, f"{other}_expected_goals_xg"),
                    })
            still_pending = []
            for available, observed_players, observed_games in pending:
                if pd.isna(available) or available >= deadline:
                    still_pending.append((available, observed_players, observed_games))
                    continue
                for club, games in observed_games.items():
                    past_teams[club].extend(games)
                for player in observed_players.itertuples():
                    opponents = observed_games.get(player.team_code, ())
                    past_players[player.id].append((player, opponents[0]["opponent"] if len(opponents) == 1 else None))
            pending = still_pending
            if previous is not None and checked:
                start = len(rows)
                for player in previous.itertuples():
                    if player.position not in ROLES or pd.isna(player.now_cost):
                        continue
                    history = past_players[player.id][-5:]
                    recent = [observed for observed, _ in history]
                    club = player.team_code
                    games = club_games[club]
                    # Target archive contributes schedule/venue only. Result fields never enter features.
                    opponent_codes = {game["opponent"] for game in games}
                    own = past_teams[club][-5:]
                    opponents = [game for rival in opponent_codes for game in past_teams[rival][-5:]]
                    first = min((game["kickoff"] for game in games), default=pd.NaT)
                    last_kickoff = max((game["kickoff"] for game in own), default=pd.NaT)
                    entry = {
                        "season": season, "week": gw, "deadline": deadline, "label_proxy": completed,
                        "id": int(player.id), "club": int(club), "role": ROLES[player.position],
                        "price": round(float(player.now_cost) * 10),
                        "points_mean": average([x.event_points for x in recent]),
                        "prior_observations": sum(pd.notna(x.event_points) for x in recent),
                        "points_last": recent[-1].event_points if recent else np.nan,
                        "minutes_mean": average([x.minutes for x in recent]),
                        "minutes_last": recent[-1].minutes if recent else np.nan,
                        "starts_mean": average([x.starts for x in recent]),
                        "fixture_count": len(games), "home_share": average([g["home"] for g in games]),
                        "own_xg": average([g["xg"] for g in own]),
                        "opp_xg": average([g["xg"] for g in opponents]),
                        "opp_xga": average([g["xga"] for g in opponents]),
                        "opponent_points_prior": average([x.event_points for x, rival in past_players[player.id]
                                                           if rival in opponent_codes]),
                        "rest_hours": (first - last_kickoff).total_seconds() / 3600,
                        "matches_last_seven_days": sum(
                            first - pd.Timedelta(days=7) <= g["kickoff"] < first for g in own),
                    }
                    entry.update({f"role_{role}": int(entry["role"] == role) for role in ROLES.values()})
                    entry.update({f"{metric}_mean": average([getattr(x, metric) for x in recent])
                                  for metric in EVENTS})
                    rows.append(entry)
                # Join realized targets only after completing the independent candidate frame.
                labels = players.set_index("id")
                for entry in rows[start:]:
                    if entry["id"] in labels.index:
                        label = labels.loc[entry["id"]]
                        entry.update(points=label.event_points, minutes=label.minutes, actual_club=int(label.team_code),
                                     appeared=bool(label.minutes > 0 or label.yellow_cards > 0 or label.red_cards > 0))
                        entry.update({f"actual_{name}": label[name] for name in EVENT_TARGETS})
            pending.append((completed, players, club_games))
            previous = players
    return pd.DataFrame(rows)



def shrinkage_calibration(data, weights=(0, 1, 3, 6, 10, 20)):
    """Select regularization on early weeks, then score the locked holdout once."""
    records = []
    for gw in (*TRAIN_VALIDATION, *HOLDOUT):
        target = data[(data.season == "2026-2027") & (data.week == gw) & data.points.notna()].copy()
        if target.empty:
            continue
        cutoff = target.deadline.iloc[0]
        early = data[(data.deadline < cutoff) & (data.label_proxy < cutoff) & data.points.notna()]
        position = target.role.map(early.groupby("role").points.mean())
        for weight in weights:
            count = target.prior_observations
            prior = target.points_mean.fillna(position)
            forecast = ((prior * count + position * weight) / (count + weight)).fillna(position)
            for error in forecast - target.points:
                records.append(("validation" if gw in TRAIN_VALIDATION else "holdout", weight, error))
    table = pd.DataFrame(records, columns=["split", "prior_weight", "error"])
    validation = table[table.split == "validation"].groupby("prior_weight").error
    selected = float(validation.apply(lambda values: values.pow(2).mean()).idxmin())
    report = []
    for (split, weight), group in table.groupby(["split", "prior_weight"]):
        if split == "holdout" and weight not in {0, 6, selected}:
            continue
        report.append({"split": split, "prior_weight": weight, "rows": len(group),
                       "mae": group.error.abs().mean(),
                       "rmse": np.sqrt(group.error.pow(2).mean())})
    return selected, pd.DataFrame(report)

def estimator():
    return HistGradientBoostingRegressor(max_iter=75, max_leaf_nodes=15, random_state=42)


def predictions(data):
    projected = []
    for gw in (*TRAIN_VALIDATION, *HOLDOUT):
        target = data[(data.season == "2026-2027") & (data.week == gw)].copy()
        if target.empty:
            continue
        cutoff = target.deadline.iloc[0]
        training = data[(data.deadline < cutoff) & (data.label_proxy < cutoff) & data.points.notna()].copy()
        minutes_fields = ["minutes_mean", "minutes_last", "starts_mean"] + M1[1:]
        minute_model = estimator().fit(training[minutes_fields], training.minutes)
        target["minutes_model"] = np.maximum(0, minute_model.predict(target[minutes_fields]))
        role_means = training.groupby("role").points.mean()
        target["role_mean"] = target.role.map(role_means)
        target["lag_mean"] = target.points_mean.fillna(target.role_mean)
        target["lag_shrunk"] = (target.lag_mean + target.role_mean) / 2
        for name, columns in VARIANTS.items():
            model = estimator().fit(training[columns], training.points)
            target[name] = model.predict(target[columns])
        for event in EVENT_TARGETS:
            label = f"actual_{event}"
            observed = training[training[label].notna()]
            mean_points = observed.groupby("role")[label].mean()
            target[f"event_prior_{event}"] = target.role.map(mean_points)
            model = estimator().fit(observed[M3], observed[label])
            target[f"event_model_{event}"] = np.maximum(0, model.predict(target[M3]))
        projected.append(target)
    result = pd.concat(projected, ignore_index=True)
    models = ["M1", "M2", "M3", "M4", "M5", "M9"]
    validation = result[result.week.isin(TRAIN_VALIDATION)].dropna(subset=["points"])
    weights = nnls(validation[models], validation.points)[0]
    weights = weights / weights.sum() if weights.sum() else np.full(len(models), 1 / len(models))
    result["M10"] = result[models] @ weights
    return result, dict(zip(models, map(float, weights)))


def scores(frame):
    names = ["role_mean", "lag_mean", "lag_shrunk", *VARIANTS, "M10"]
    metrics = []
    for split, weeks in (("validation", TRAIN_VALIDATION), ("holdout", HOLDOUT)):
        data = frame[frame.week.isin(weeks)].dropna(subset=["points"])
        for name in names:
            diff = data[name] - data.points
            metrics.append({"split": split, "model": name, "target": "points", "rows": len(data),
                            "mae": diff.abs().mean(), "rmse": np.sqrt(diff.pow(2).mean()),
                            "bias": diff.mean()})
        for name in ("minutes_mean", "minutes_model"):
            diff = data[name].fillna(0) - data.minutes
            metrics.append({"split": split, "model": name, "target": "minutes", "rows": len(data),
                            "mae": diff.abs().mean(), "rmse": np.sqrt(diff.pow(2).mean()),
                            "bias": diff.mean()})
        for event in EVENT_TARGETS:
            target = f"actual_{event}"
            known = data[data[target].notna()]
            for kind in ("prior", "model"):
                diff = known[f"event_{kind}_{event}"] - known[target]
                metrics.append({"split": split, "model": kind, "target": event, "rows": len(known),
                                "mae": diff.abs().mean(), "rmse": np.sqrt(diff.pow(2).mean()),
                                "bias": diff.mean()})
    return pd.DataFrame(metrics)


def squad_scores(frame):
    names = ("lag_mean", "lag_shrunk", "M1", "M2", "M3", "M4", "M5", "M9", "M10", "hold")

    def forecasts(data, model):
        return tuple(Forecast(Player(row.id, row.club, row.role, row.price),
                              (getattr(row, model),)) for row in data.itertuples())

    initial = draft_squad(forecasts(frame[frame.week == HOLDOUT.start], "lag_mean"), 1000)
    state = dict.fromkeys(names, initial)
    results = []
    for week in sorted(set(frame.week).intersection(HOLDOUT)):
        table = frame[frame.week == week].set_index("id", drop=False)
        for name in names:
            model = "lag_mean" if name == "hold" else name
            decision = optimize(forecasts(table, model), state[name], 1, max_transfers=0 if name == "hold" else 15)
            state[name] = decision.state
            selected = decision.weekly_lineups[0]
            squad = tuple(dict(decision.state.purchase_prices))
            rank = lambda player: (-table.loc[player, model], player)
            bench = tuple(sorted(set(squad) - set(selected), key=rank))
            captain, vice = sorted(selected, key=rank)[:2]
            labels = table.loc[list(squad)]
            played = labels.points.notna().all()
            if played:
                outcomes = {row.id: Outcome(row.role, int(row.points), bool(row.appeared))
                            for row in labels.itertuples()}
                final = settle(selected, bench, captain, vice, outcomes, hit_points=decision.hit_points)
            results.append({
                "policy": name, "week": week, "net": final.points if played else np.nan,
                "gross": final.points + decision.hit_points if played else np.nan,
                "captain_bonus": final.captain_bonus if played else np.nan,
                "hits": decision.hit_points, "transfers": len(decision.incoming),
                "missing_squad_labels": int(labels.points.isna().sum()), "bank_tenths": decision.state.bank_tenths,
            })
    return pd.DataFrame(results), initial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="extracted FPL-Core-Insights data directory")
    parser.add_argument("output", type=Path)
    parser.add_argument("--calibration-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=2):
        data = dataset(args.data)
        if args.calibration_only:
            selected, calibration = shrinkage_calibration(data)
            calibration.to_csv(args.output / "shrinkage-calibration.csv", index=False)
            print(calibration.to_string(index=False))
            print(f"Selected by validation RMSE: {selected:g}")
            return
        projected, weights = predictions(data)
        metrics = scores(projected)
        squads, start = squad_scores(projected)
    metrics.to_csv(args.output / "player-metrics.csv", index=False)
    squads.to_csv(args.output / "weekly-squad-metrics.csv", index=False)
    totals = squads.groupby("policy", sort=False).agg(
        gross=("gross", lambda x: x.sum(min_count=len(x))),
        hits=("hits", "sum"), net=("net", lambda x: x.sum(min_count=len(x))),
        transfers=("transfers", "sum"), captain_bonus=("captain_bonus", "sum"),
        scored_rounds=("net", "count"),
    )
    totals.to_csv(args.output / "squad-totals.csv")
    metadata = {
        "classification": "Exploratory retrospective diagnostic; source publication times unverified",
        "validation": sorted(set(projected.week).intersection(TRAIN_VALIDATION)),
        "holdout": sorted(set(projected.week).intersection(HOLDOUT)),
        "excluded_unsettled_holdout_rounds": sorted(set(HOLDOUT) - set(projected.week)),
        "model_seed": 42, "eligibility": "prior archived week only",
        "historical_result_availability_proxy": "last league kickoff plus three hours, settled rounds only",
        "target_schedule": "retrospective fixture assignment and home/away; no realized target score/xG features",
        "hold_policy_initial_budget_tenths": 1000, "initial_squad": start.purchase_prices,
        "starting_bank_tenths": start.bank_tenths, "initial_free_transfers": start.free_transfers,
        "horizon": 1, "chips": "disabled for all policies", "weights": weights,
        "candidate_rows": len(projected),
        "missing_target_labels": int(projected.points.isna().sum()),
        "skipped_models": {"M6": "one verified prospective lineup capture does not cover the range",
                           "M7": "formation series has no verified publication coverage",
                           "M8": "shared fixtures are not individual duels",
                           "M9_weather": "no archived forecast history for those deadlines"},
    }
    (args.output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(totals.to_string())


if __name__ == "__main__":
    main()
