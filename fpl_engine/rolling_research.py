"""Evaluate next-GW and next-club-match projections from retrospective schedules."""

import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from fpl_engine.challengers import SPLITS, add_rates, paired_interval, weekly_policies
from fpl_engine.forecast import Forecast, Player
from fpl_engine.research import dataset

DECAY = 0.825


def club_schedule(root, season):
    clubs = defaultdict(list)
    for directory in sorted((root / season / "By Gameweek").glob("GW*"),
                            key=lambda path: int(path.name[2:])):
        path = directory / "fixtures.csv"
        if not path.exists():
            continue
        frame = pd.read_csv(path, usecols=["match_id", "home_team", "away_team", "kickoff_time"])
        for row in frame[frame.match_id.astype(str).str.contains("-prem-", regex=False)].itertuples():
            week = int(directory.name[2:])
            kickoff = pd.to_datetime(row.kickoff_time, utc=True, errors="coerce")
            clubs[int(row.home_team)].append((week, kickoff, row.match_id))
            clubs[int(row.away_team)].append((week, kickoff, row.match_id))
    return {club: tuple(sorted(set(games))) for club, games in clubs.items()}


def match_segment(schedule, week, matches):
    """Select a chronological prefix and reject horizons that cut a double GW."""
    upcoming = [item for item in schedule if item[0] >= week]
    if matches is None:
        return tuple(item for item in upcoming if item[0] == week)
    if len(upcoming) < matches:
        return None
    if len(upcoming) > matches and upcoming[matches - 1][0] == upcoming[matches][0]:
        return None
    return tuple(upcoming[:matches])


def estimates(rate, prior, segment, origin_week):
    """Keep the origin GW unchanged and shrink later games toward position."""
    flat = rate * len(segment)
    shrunk = sum(prior + (rate - prior) * (1 if week == origin_week else DECAY ** index)
                 for index, (week, _, _) in enumerate(segment))
    return flat, shrunk


def horizon_rows(root, data):
    rows, excluded = [], defaultdict(int)
    for season, (validation, evaluation) in SPLITS.items():
        schedules = club_schedule(root, season)
        pool = data[data.season == season]
        labels = {(row.week, row.id): (row.actual_club, row.points) for row in pool.itertuples()}
        for week in (*validation, *evaluation):
            target = pool[pool.week == week].copy()
            if target.empty:
                continue
            cutoff = target.deadline.iloc[0]
            training = data[(data.deadline < cutoff) & (data.label_proxy < cutoff) & data.points.notna()]
            if training.empty:
                continue
            previous = training[training.season == season]
            target = add_rates(target, previous if not previous.empty else training.assign(id=-1))
            # Normalize the recent weekly champion to matches for this distinct experiment.
            matched_training = training[training.actual_club == training.club]
            matched_previous = previous[previous.actual_club == previous.club]
            past = matched_previous.groupby("id", sort=False).tail(5)
            individual = past.groupby("id")[["points", "fixture_count"]].sum()
            by_position = matched_training.groupby("role")[["points", "fixture_count"]].sum()
            position_rate = by_position.points / by_position.fixture_count.replace(0, np.nan)

            @lru_cache(maxsize=None)
            def segment(club, matches):
                return match_segment(schedules.get(club, ()), week, matches)

            for player in target.itertuples():
                prior = position_rate.get(player.role, np.nan)
                rate = prior
                if player.id in individual.index and individual.loc[player.id, "fixture_count"] > 0:
                    rate = individual.loc[player.id, "points"] / individual.loc[player.id, "fixture_count"]
                if not np.isfinite(rate) or not np.isfinite(prior):
                    excluded["unknown_prior"] += 1
                    continue
                for name, count in (("next_gw", None), ("next_3_games", 3), ("next_5_games", 5)):
                    matches = segment(player.club, count)
                    if matches is None:
                        excluded[f"{name}_partial_double_or_short_schedule"] += 1
                        continue
                    label_weeks = sorted({item[0] for item in matches}) if count else [week]
                    known = [labels.get((w, player.id)) for w in label_weeks]
                    if any(value is None or value[0] != player.club or pd.isna(value[1]) for value in known):
                        excluded[f"{name}_missing_or_changed_club"] += 1
                        continue
                    flat, shrink = estimates(rate, prior, matches, week)
                    actual = sum(value[1] for value in known)
                    for model, predicted in (("flat_per_match", flat), ("decay_to_position", shrink)):
                        rows.append({
                            "season": season, "week": week, "player_id": player.id, "horizon": name,
                            "model": model, "matches": len(matches), "expected": predicted, "actual": actual,
                            "error": predicted - actual, "split": "validation" if week in validation else "evaluation",
                        })
                    if count is None:
                        rows.append({"season": season, "week": week, "player_id": player.id,
                                     "horizon": name, "model": "recent5_champion", "matches": len(matches),
                                     "expected": player.recent5, "actual": actual, "error": player.recent5 - actual,
                                     "split": "validation" if week in validation else "evaluation"})
    return pd.DataFrame(rows), dict(excluded)



def rolling_weekly_points(rate, prior, schedule, origin, window, games):
    """Sum the first club games, preserving the entire first GW."""
    weekly = [0.0] * window
    upcoming = [item for item in schedule if origin <= item[0] < origin + window]
    for index, (week, _, _) in enumerate(upcoming):
        if index >= games and week != origin:
            break
        weight = 1 if week == origin else DECAY ** index
        weekly[week - origin] += prior + weight * (rate - prior)
    return tuple(weekly)


def adaptive_window(fixture_count, rest_hours, opponent_xga):
    if fixture_count > 1 or pd.notna(rest_hours) and rest_hours < 72:
        return 2
    if fixture_count == 0 or pd.notna(opponent_xga) and opponent_xga < 1.15:
        return 5
    return 4


def decision_replay(root, data, *, expanded=False, audit_hits=False):
    choices = {"champion": ("recent5", 1, "hits", "top"), "hold": ("recent5", 1, "hold", "top")}
    choices.update({f"next_{games}_{mode}": (f"rolling{games}", 8, mode, "top")
                    for games in (3, 5) for mode in ("free", "hits")})
    if expanded:
        choices.update({f"next_{games}_{mode}": (f"rolling{games}", 8, mode, "top")
                        for games in (1, 2, 4) for mode in ("free", "hits")})
        choices.update({f"next_5_buffer{margin}": ("rolling5", 8, f"buffer{margin}", "top")
                        for margin in (2, 4)})
        choices["adaptive_free"] = ("rolling_adaptive", 8, "free", "top")
        choices["adaptive_buffer4"] = ("rolling_adaptive", 8, "buffer4", "top")
    if audit_hits:
        choices = {key: value for key, value in choices.items()
                   if key in {"champion", "next_5_hits", "next_5_buffer2", "next_5_buffer4"}}
    details, comparisons = [], []
    for season, (_, evaluation) in SPLITS.items():
        schedules = club_schedule(root, season)
        previous = data[data.season == season]
        frames = []
        for week in evaluation:
            target = previous[previous.week == week].copy()
            if target.empty:
                continue
            cutoff = target.deadline.iloc[0]
            known = data[(data.deadline < cutoff) & (data.label_proxy < cutoff) & data.points.notna()]
            local = known[known.season == season]
            target = add_rates(target, local if not local.empty else known.assign(id=-1))
            matched = known[known.actual_club == known.club]
            positions = matched.groupby("role")[["points", "fixture_count"]].sum()
            prior = positions.points / positions.fixture_count.replace(0, np.nan)
            recent = matched[matched.season == season].groupby("id", sort=False).tail(5)
            totals = recent.groupby("id")[["points", "fixture_count"]].sum()
            rates = totals.points / totals.fixture_count.replace(0, np.nan)
            target["position_rate"] = target.role.map(prior)
            target["fixture_rate"] = target.id.map(rates).fillna(target.position_rate)
            frames.append(target)
        frame = pd.concat(frames, ignore_index=True)

        def project(table, variant, window):
            count = None if variant == "rolling_adaptive" else int(variant.removeprefix("rolling"))
            return tuple(Forecast(Player(row.id, row.club, row.role, row.price),
                                  rolling_weekly_points(row.fixture_rate, row.position_rate,
                                                       schedules.get(row.club, ()), row.week, window,
                                                       count if count is not None else adaptive_window(
                                                           row.fixture_count, row.rest_hours, row.opp_xga)))
                         for row in table.itertuples())

        rows, _ = weekly_policies(frame, evaluation, choices, free_cap=5, projector=project, audit_hits=audit_hits)
        rows["season"] = season
        details.append(rows)
        champion = rows[rows.policy == "champion"].set_index("week").net
        for label, group in rows.groupby("policy"):
            joined = pd.concat({"net": group.set_index("week").net, "champion": champion}, axis=1).dropna()
            delta = joined.net - joined.champion
            low, high = paired_interval(delta.to_numpy())
            common_rows = group[group.week.isin(joined.index)]
            comparisons.append({
                "season": season, "policy": label, "weeks": len(joined),
                "gross": common_rows.gross.sum(), "hits": common_rows.hits.sum(),
                "net": joined.net.sum(), "net_delta": delta.sum(),
                "transfers": common_rows.transfers.sum(),
                "worst_weekly_delta": delta.min(), "weeks_below_champion": int((delta < 0).sum()),
                "delta_per_transfer": delta.sum() / common_rows.transfers.sum()
                if common_rows.transfers.sum() else None,
                "mean_weekly_delta_interval_low": low, "mean_weekly_delta_interval_high": high,
            })
    return pd.concat(details, ignore_index=True), pd.DataFrame(comparisons)


def error_tradeoffs(rows):
    """Explain aggregate MAE/RMSE disagreement on matched forecast rows."""
    subset = rows[(rows.horizon != "next_gw") & rows.model.isin(("flat_per_match", "decay_to_position"))]
    wide = subset.pivot(index=["season", "split", "week", "player_id", "horizon"],
                        columns="model", values="error").dropna().reset_index()
    wide["flat_error_band"] = pd.cut(wide.flat_per_match.abs(), [-np.inf, 2, 5, np.inf],
                                    labels=["up to 2", "2 to 5", "above 5"])
    wide["abs_change"] = wide.decay_to_position.abs() - wide.flat_per_match.abs()
    wide["sq_change"] = wide.decay_to_position ** 2 - wide.flat_per_match ** 2
    wide["abs_worsened"] = wide.abs_change > 1e-9
    return wide.groupby(["season", "split", "horizon", "flat_error_band"], observed=True).agg(
        rows=("abs_change", "size"), abs_worsened=("abs_worsened", "sum"),
        absolute_error_delta=("abs_change", "sum"), squared_error_delta=("sq_change", "sum"),
    ).reset_index()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--decisions", action="store_true")
    parser.add_argument("--expanded", action="store_true")
    parser.add_argument("--audit-hits", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=2):
        data = dataset(args.data)
        if args.decisions or args.audit_hits:
            details, summary = decision_replay(args.data, data, expanded=args.expanded or args.audit_hits,
                                               audit_hits=args.audit_hits)
            details.to_csv(args.output / "decision-weeks.csv", index=False)
            summary.to_csv(args.output / "decision-summary.csv", index=False)
            print(summary.to_string(index=False))
            return
        rows, excluded = horizon_rows(args.data, data)
    report = rows.groupby(["season", "split", "horizon", "model"]).error.agg(
        rows="size", bias="mean", mae=lambda x: x.abs().mean(),
        rmse=lambda x: np.sqrt(x.pow(2).mean()),
    )
    report.to_csv(args.output / "forecast-errors.csv")
    error_tradeoffs(rows).to_csv(args.output / "error-tradeoffs.csv", index=False)
    (args.output / "coverage.json").write_text(json.dumps({
        "classification": "Retrospective fixture assignment and publication times unverified",
        "future_inputs": "Archived fixture assignment only; no future realized features",
        "decay": DECAY, "match_horizons": [3, 5],
        "exclusions": excluded, "decision_scope": "Player forecast experiment, not cumulative policy performance",
    }, indent=2) + "\n")
    print(report.to_string())


if __name__ == "__main__":
    main()
