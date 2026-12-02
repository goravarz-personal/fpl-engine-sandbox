"""Predeclared challenger replay with cumulative decision scoring."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from threadpoolctl import threadpool_limits

from fpl_engine.forecast import Forecast, Player
from fpl_engine.research import M2, M3, dataset, estimator
from fpl_engine.scoring import Outcome, settle
from fpl_engine.transfers import draft_squad, optimize

SPLITS = {"2025-2026": (range(8, 24), range(27, 39)),
          "2026-2027": (range(2, 9), range(9, 12))}
WINDOWS = (1, 3, 5)
SHRINK = (1, 3, 6)
CANDIDATE = ("recent5", "recent1", "recent3", "shrink1", "shrink3", "shrink6",
             "minutes_adjusted", "event", "event_top_tail")
SEED = 42


def add_rates(frame, history):
    rates = {}
    for window in WINDOWS:
        recent = history.groupby("id", sort=False).tail(window)
        rates[window] = recent.groupby("id").points.agg(["mean", "count", "sum"])
        frame[f"recent{window}"] = frame.id.map(rates[window]["mean"])
    prior = frame.role.map(history.groupby("role").points.mean()).fillna(history.points.mean())
    for window in WINDOWS:
        frame[f"recent{window}"] = frame[f"recent{window}"].fillna(prior)
    count = frame.id.map(rates[5]["count"]).fillna(0)
    total = frame.id.map(rates[5]["sum"]).fillna(0)
    for weight in SHRINK:
        frame[f"shrink{weight}"] = (total + weight * prior) / (count + weight)
    known = history.groupby("id")[["points", "minutes"]].sum()
    pos = history.groupby("role")[["points", "minutes"]].sum()
    pos_rate = frame.role.map(pos.points / pos.minutes)
    player_points = frame.id.map(known.points).fillna(0)
    player_minutes = frame.id.map(known.minutes).fillna(0)
    frame["per_minute"] = (player_points + 270 * pos_rate) / (player_minutes + 270)
    return frame


def build_predictions(data, season, validation, holdout):
    predictions = []
    for week in (*validation, *holdout):
        frame = data[(data.season == season) & (data.week == week)].copy()
        if frame.empty:
            continue
        deadline = frame.deadline.iloc[0]
        training = data[(data.deadline < deadline) & (data.label_proxy < deadline) & data.points.notna()]
        if training.empty:
            continue
        previous = training[training.season == season]
        # Early-season priors may borrow previous seasons, without treating IDs as portable.
        recent = previous if not previous.empty else training.assign(id=-1)
        frame = add_rates(frame, recent)
        x_minutes = M2[1:]
        minute_model = estimator().fit(training[x_minutes], training.minutes)
        frame["minutes_model"] = np.maximum(0, minute_model.predict(frame[x_minutes]))
        frame["minutes_adjusted"] = frame.per_minute * frame.minutes_model
        frame["event"] = estimator().fit(training[M3], training.points).predict(frame[M3])
        frame["p_appear"] = np.clip(
            estimator().fit(training[x_minutes], training.appeared.astype(float)).predict(frame[x_minutes]), 0, 1,
        )
        predictions.append(frame)
    result = pd.concat(predictions, ignore_index=True)
    early = result[result.week.isin(validation) & result.points.notna()]
    if early.empty:
        raise ValueError(f"No validation labels for {season}")
    threshold = float(early.event.quantile(0.90))
    top = early[early.event >= threshold]
    mapping = IsotonicRegression(out_of_bounds="clip").fit(top.event, top.points)
    result["event_top_tail"] = result.event
    mask = result.event >= threshold
    result.loc[mask, "event_top_tail"] = mapping.predict(result.loc[mask, "event"])
    return result, threshold


def player_metrics(frame, split):
    metrics = []
    for name in CANDIDATE:
        error = frame[name] - frame.points
        top = frame.nlargest(max(1, len(frame) // 10), name)
        metrics.append({
            "split": split, "model": name, "rows": len(frame), "mae": error.abs().mean(),
            "rmse": np.sqrt(error.pow(2).mean()), "bias": error.mean(),
            "top_decile_bias": (top[name] - top.points).mean(),
        })
    return metrics


def paired_interval(deltas):
    if not len(deltas):
        return None, None
    rng = np.random.default_rng(SEED)
    boot = rng.choice(deltas, size=(4000, len(deltas)), replace=True).mean(axis=1)
    return tuple(map(float, np.quantile(boot, [0.025, 0.975])))


def score_decision(table, score, choice, captain_policy, hits, offset=0, chip=None):
    lineup = choice.weekly_lineups[offset]
    squad = dict(choice.state.purchase_prices)
    bench = tuple(sorted(set(squad) - set(lineup), key=lambda key: (-score[key], key)))
    if captain_policy == "appearance_aware":
        pairs = ((a, b) for a in lineup for b in lineup if a != b)
        captain, vice = max(pairs, key=lambda pair: (
            score[pair[0]] + (1 - table.loc[pair[0], "p_appear"]) * score[pair[1]],
            -pair[0], -pair[1],
        ))
    else:
        captain, vice = sorted(lineup, key=lambda key: (-score[key], key))[:2]
    if not set(squad) <= set(table.index):
        return None
    labels = table.loc[list(squad)]
    if labels.points.isna().any():
        return None
    outcome = {row.id: Outcome(row.role, int(row.points), bool(row.appeared))
               for row in labels.itertuples()}
    return settle(lineup, bench, captain, vice, outcome, hit_points=hits,
                  bench_boost=chip == "bench_boost", triple_captain=chip == "triple_captain")


def weekly_policies(frame, rounds, names, *, free_cap, projector=None, audit_hits=False):
    weeks = sorted(set(frame.week).intersection(rounds))
    if not weeks:
        raise ValueError("No rounds for decision comparison")

    def candidates(table, model, horizon):
        return tuple(Forecast(Player(row.id, row.club, row.role, row.price),
                              (getattr(row, model),) * horizon) for row in table.itertuples())

    initial = draft_squad(candidates(frame[frame.week == weeks[0]], "recent5", 1), 1000)
    carry = dict.fromkeys(names, initial)
    rows = []
    for week in weeks:
        table = frame[frame.week == week].set_index("id", drop=False)
        for key, (model, horizon, mode, captain_policy) in names.items():
            state = carry[key]
            if not set(dict(state.purchase_prices)) <= set(table.id):
                rows.append({"policy": key, "week": week, "failure": "owned player left archived pool"})
                continue
            window = min(horizon, 39 - week)
            cap = 0 if mode == "hold" else state.free_transfers if mode == "free" else 15
            entries = (projector(table, model, window) if projector and model.startswith("rolling")
                       else candidates(table, model, window))
            score = {entry.player.player_id: entry.weekly_points[0] for entry in entries}
            penalty = 4 + (int(mode.removeprefix("buffer")) if mode.startswith("buffer") else 0)
            choice = optimize(entries, state, window,
                              free_transfer_cap=free_cap, hit_cost=penalty, max_transfers=cap,
                              extra_captain=captain_policy == "joint")
            hits = 4 * max(0, len(choice.incoming) - state.free_transfers)
            carry[key] = choice.state
            final = score_decision(table, score, choice, captain_policy, hits)
            if final is None:
                rows.append({"policy": key, "week": week, "failure": "missing owned label"})
                continue
            counter = {}
            if audit_hits and hits:
                free = optimize(entries, state, window, free_transfer_cap=free_cap,
                                hit_cost=4, max_transfers=state.free_transfers,
                                extra_captain=captain_policy == "joint")
                free_final = score_decision(table, score, free, captain_policy, 0)
                if free_final is not None:
                    counter = {"same_state_free_gross": free_final.points,
                               "paid_vs_free_same_week_net": final.points - free_final.points,
                               "modeled_window_net_delta": choice.net_expected_points
                               + choice.hit_points - hits - free.net_expected_points}
                    if window >= 3 and captain_policy == "top":
                        deltas = [final.points - free_final.points]
                        for offset in (1, 2):
                            labels = frame[frame.week == week + offset].set_index("id", drop=False)
                            expected = {entry.player.player_id: entry.weekly_points[offset] for entry in entries}
                            paid = score_decision(labels, expected, choice, "top", 0, offset)
                            unpaid = score_decision(labels, expected, free, "top", 0, offset)
                            if paid is None or unpaid is None:
                                break
                            deltas.append(paid.points - unpaid.points)
                        if len(deltas) == 3:
                            counter["paid_vs_free_three_week_hold_net"] = sum(deltas)
            rows.append({
                "policy": key, "week": week, "net": final.points,
                "gross": final.points + hits, "hits": hits,
                "transfers": len(choice.incoming), "captain_bonus": final.captain_bonus,
                "bank_tenths": choice.state.bank_tenths, "failure": "", **counter,
            })
    return pd.DataFrame(rows), initial


def run(root, output):
    output.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=2):
        source = dataset(root)
        details, metrics, comparisons, protocol = [], [], [], {}
        policies = {key: (key, 1, "hits", "top") for key in CANDIDATE}
        policies |= {f"recent5_h{length}_{mode}": ("recent5", length, mode, "top")
                     for length in (1, 3, 5, 8) for mode in ("free", "hits")
                     if (length, mode) != (1, "hits")}
        policies |= {"hold": ("recent5", 1, "hold", "top"),
                     "recent5_appearance_captain": ("recent5", 1, "hits", "appearance_aware")}
        for season, (validation, holdout) in SPLITS.items():
            frame, threshold = build_predictions(source, season, validation, holdout)
            for split, weeks in (("validation", validation), ("evaluation", holdout)):
                selected = frame[frame.week.isin(weeks)].dropna(subset=["points"])
                metrics.extend({"season": season, **row} for row in player_metrics(selected, split))
            weeks, initial = weekly_policies(frame, holdout, policies, free_cap=5)
            weeks["season"] = season
            details.append(weeks)
            champion = weeks[weeks.policy == "recent5"].set_index("week").net
            for policy, scores in weeks.groupby("policy"):
                net = scores.set_index("week").net
                matched = pd.concat({"net": net, "champion": champion}, axis=1).dropna()
                deltas = matched.net - matched.champion
                low, high = paired_interval(deltas.to_numpy())
                comparisons.append({
                    "season": season, "policy": policy, "common_weeks": len(matched),
                    "net": matched.net.sum(), "champion_net": matched.champion.sum(),
                    "net_delta": deltas.sum(), "gross": scores[scores.week.isin(matched.index)].gross.sum(),
                    "hits": scores[scores.week.isin(matched.index)].hits.sum(),
                    "captain_bonus": scores[scores.week.isin(matched.index)].captain_bonus.sum(),
                    "mean_weekly_delta_interval_low": low, "mean_weekly_delta_interval_high": high,
                })
            protocol[season] = {"validation": list(validation), "evaluation": list(holdout),
                                "actual_rounds": sorted(set(weeks.week)), "top_tail_cutoff": threshold,
                                "initial_purchase_prices": initial.purchase_prices,
                                "initial_bank_tenths": initial.bank_tenths, "initial_free_transfers": 1,
                                "unavailable_labels": int(frame.points.isna().sum())}
    pd.concat(details).to_csv(output / "weekly.csv", index=False)
    pd.DataFrame(metrics).to_csv(output / "players.csv", index=False)
    summary = pd.DataFrame(comparisons)
    summary.to_csv(output / "summary.csv", index=False)
    (output / "protocol.json").write_text(json.dumps({
        "classification": "retrospective exploratory; unverified archive publication times",
        "past_outcome_gate": "archived finished/checked and last kickoff + three hours",
        "rules": "season-specific position/scoring labels, four-point hits and five-free-transfer cap; chips disabled in both seasons",
        "evaluation_overlap": "2025/26 appeared as training in v1; 2026/27 GW9–11 were already scored; neither is independent",
        "horizon": "fixed-origin flat points carried forward; receding decisions, no future results or schedule used",
        "bootstrap": "paired weeks resampled 4000 times; descriptive, ignores serial dependence",
        "seed": SEED, "seasons": protocol,
    }, indent=2) + "\n")
    print(summary.to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.data, args.output)


if __name__ == "__main__":
    main()
