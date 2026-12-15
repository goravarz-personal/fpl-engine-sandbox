"""Two-date retrospective continuous-ownership comparison for the fixed score PMF."""

from collections import Counter
from dataclasses import asdict, replace
import json
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.scoring import settle
from fpl_engine.transfers import draft_squad, optimize, sale_price
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import forecasts, read_checked

INITIAL_BUDGET_TENTHS = 1000
POLICIES = ("recent_five", "minutes_hurdle")


def challenger_vectors(vectors, predictions, counts):
    """Never override champion availability, blanks, doubles or missing estimates."""
    changed = []
    for entry in vectors:
        pid = entry.player.player_id
        if counts[entry.player.club] == 1 and entry.weekly_points[0] is not None and pid in predictions:
            pmf = predictions[pid]["minutes_hurdle"]
            score = sum(points * probability for points, probability in pmf.items())
            entry = replace(entry, weekly_points=(score, *entry.weekly_points[1:]))
        changed.append(entry)
    return tuple(changed)


def act(snapshot, vectors, current, rules, *, allow_transfers=True):
    limit = current.free_transfers if allow_transfers else 0
    move = optimize(vectors, current, 1, include_captain=True, max_transfers=limit,
                    free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
    xi, = move.weekly_lineups
    forecast = {row.player.player_id: row for row in vectors}
    market = {pid: row.player.price_tenths for pid, row in forecast.items()}
    owned = dict(current.purchase_prices)
    captain, vice = select_captains(xi, vectors, snapshot)
    bench = sorted(dict(move.state.purchase_prices).keys() - set(xi), key=lambda pid: (
        forecast[pid].player.position != "GK", forecast[pid].weekly_points[0] is None,
        -(forecast[pid].weekly_points[0] or 0), pid))
    points = {pid: row.weekly_points[0] for pid, row in forecast.items()}
    return move.state, {
        "week": snapshot.week, "xi": xi, "bench": bench, "captain": captain, "vice": vice,
        "projected_net": sum(points[pid] for pid in xi) + points[captain] - move.hit_points,
        "hit_points": move.hit_points, "before": asdict(current), "after": asdict(move.state),
        "incoming": {pid: market[pid] for pid in move.incoming},
        "outgoing": {pid: sale_price(owned[pid], market[pid]) for pid in move.outgoing},
    }


def score(row, labels):
    xi, bench = tuple(row["xi"]), tuple(row["bench"])
    missing = set(xi + bench) - labels.players.keys()
    if missing:
        return {"excluded": {pid: labels.excluded.get(pid, "missing") for pid in sorted(missing)}}
    return asdict(settle(xi, bench, row["captain"], row["vice"], labels.players, hit_points=row["hit_points"]))


def run():
    sources = ((GW13, SHA13, "gw13-checked-receipts.zip"),
               (GW14, SHA14, "gw14-checked-receipts.zip"))
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    states, initial = {}, None
    policies = {name: [] for name in POLICIES}
    snapshots = {}
    previous = None
    # Compute every path without passing any target settlement into planning.
    for path, digest, _ in sources:
        snapshot, captures = read_input_archive(path, digest)
        if previous is not None and not (
            snapshot.season == previous.season and snapshot.week == previous.week + 1
            and before_deadline(previous.deadline, snapshot.players_captured_at)
            and before_deadline(previous.deadline, snapshot.fixtures_captured_at)
        ):
            raise ValueError("Next market was not captured after the previous consecutive deadline")
        previous = snapshot
        snapshots[path] = snapshot
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        recent, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        counts = Counter(club for fixture in snapshot.fixtures if fixture.week == snapshot.week
                         for club in (fixture.home, fixture.away))
        estimates = forecasts(snapshot, captures)
        hurdle = challenger_vectors(recent, estimates, counts)
        if initial is None:
            initial = draft_squad(recent, INITIAL_BUDGET_TENTHS)
            states = dict.fromkeys(POLICIES, initial)
        for policy, vectors in zip(POLICIES, (recent, hurdle), strict=True):
            states[policy], decision = act(snapshot, vectors, states[policy], rules)
            policies[policy].append(decision)

    auditors = {}
    for path, digest, filename in sources:
        snapshot = snapshots[path]
        receipts = read_checked(ROOT / filename)
        ordinary = checked_fixture_outcomes(snapshot, receipts)
        revised = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=True)
        auditors[snapshot.week] = {"origin_sha256": digest,
                                   "settlement_sha256": {k: e.digest for k, (_, e) in receipts.items()}}
        for rows in policies.values():
            row = next(row for row in rows if row["week"] == snapshot.week)
            row["strict"] = score(row, ordinary)
            row["same_round_kickoff_revision"] = score(row, revised)

    totals = {}
    for policy, rows in policies.items():
        totals[policy] = {
            mode: sum(row[mode]["points"] for row in rows) if all("points" in row[mode] for row in rows) else None
            for mode in ("strict", "same_round_kickoff_revision")
        }
    differences = {left["week"]: [key for key in ("incoming", "outgoing", "xi", "bench", "captain", "vice")
                                    if left[key] != right[key]]
                   for left, right in zip(*policies.values(), strict=True)}
    return {"classification": "Retrospective synthetic ownership from archived official markets; no prospective seal",
            "origins": auditors, "initial": asdict(initial), "policies": policies, "cumulative_net": totals,
            "changed_decision_fields": differences}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
