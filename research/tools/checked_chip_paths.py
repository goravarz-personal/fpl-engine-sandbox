"""Settle predeclared chip and transfer policies on consecutive checked markets."""

from dataclasses import asdict
import json
from pathlib import Path

from fpl_engine.captaincy import select_captains
from fpl_engine.chips import Chip, ChipState, chip_options
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.scoring import settle
from fpl_engine.transfers import NoLegalPlan, draft_squad, sale_price
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked

INITIAL_BUDGET_TENTHS = 1000
MODES = {"strict": False, "same_round_kickoff_revision": True}


def load_markets(sources, profile):
    markets = []
    for path, digest, checked in sources:
        snapshot, captures = read_input_archive(path, digest)
        if markets:
            prior = markets[-1][0]
            if (snapshot.season != prior.season or snapshot.week != prior.week + 1
                    or not before_deadline(prior.deadline, snapshot.players_captured_at)
                    or not before_deadline(prior.deadline, snapshot.fixtures_captured_at)):
                raise ValueError("Require fresh, consecutive predeadline markets")
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        points, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        markets.append((snapshot, points, rules, digest, checked))
    return markets


def recorded_move(snapshot, vectors, original, option):
    """Keep active and carried ownership distinct, especially after Free Hit."""
    transfer = option.transfer
    xi, = transfer.weekly_lineups
    projection = {row.player.player_id: row for row in vectors}
    before = dict(original.purchase_prices)
    captain, vice = select_captains(xi, vectors, snapshot)
    active = dict(transfer.state.purchase_prices)
    bench = tuple(sorted(active.keys() - set(xi), key=lambda pid: (
        projection[pid].player.position != "GK",
        projection[pid].weekly_points[0] is None,
        -(projection[pid].weekly_points[0] or 0), pid)))
    return {
        "week": snapshot.week, "chip": option.chip,
        "before": asdict(original),
        "active": {"purchase_prices": transfer.state.purchase_prices, "bank_tenths": transfer.state.bank_tenths},
        "carried": asdict(option.carried),
        "ledger": option.inventory.played, "hits": transfer.hit_points,
        "projected_objective": option.expected_points,
        "incoming_buy_tenths": {pid: projection[pid].player.price_tenths for pid in transfer.incoming},
        "outgoing_sale_tenths": {pid: sale_price(before[pid], projection[pid].player.price_tenths)
                                 for pid in transfer.outgoing},
        "xi": xi, "bench": bench, "captain": captain, "vice": vice,
    }


def choose(options, chip):
    return next((option for option in options if option.chip == chip), None)


def plan(markets):
    initial = draft_squad(markets[0][1], INITIAL_BUDGET_TENTHS)
    specs = {"free_only": (None, None, True), "allow_hits": (None, None, False)}
    specs.update({f"{chip.value}_{snapshot.week}": (snapshot.week, chip, True)
                  for snapshot, *_ in markets for chip in Chip})
    # Share identical prefixes but retain a separate carried state after divergence.
    cache, paths, excluded = {}, {}, {}
    for name, (chip_week, chip, free_only) in specs.items():
        state, ledger = initial, ChipState()
        rows = []
        for snapshot, vectors, rules, *_ in markets:
            key = snapshot.week, state, ledger, free_only
            if key not in cache:
                try:
                    cache[key] = chip_options(
                        vectors, state, ledger, rules.chips, snapshot.week, 1,
                        free_only=free_only, include_captain=True,
                        free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost,
                        max_transfers=min(15, state.free_transfers + 1) if not free_only else 15,
                    )
                except NoLegalPlan:
                    cache[key] = ()
            option = choose(cache[key], chip if chip_week == snapshot.week else None)
            if option is None:
                excluded[name] = {"week": snapshot.week, "reason": "no legal requested option"}
                break
            rows.append(recorded_move(snapshot, vectors, state, option))
            state, ledger = option.carried, option.inventory
        else:
            paths[name] = rows
    return initial, paths, excluded


def score(row, labels):
    missing = (set(row["xi"]) | set(row["bench"])) - labels.players.keys()
    if missing:
        return {"missing": {pid: labels.excluded.get(pid, "missing") for pid in sorted(missing)}}
    return asdict(settle(row["xi"], row["bench"], row["captain"], row["vice"], labels.players,
                         hit_points=row["hits"], bench_boost=row["chip"] == Chip.BENCH_BOOST,
                         triple_captain=row["chip"] == Chip.TRIPLE_CAPTAIN))


def run():
    sources = ((GW13, SHA13, ROOT / "gw13-checked-receipts.zip"),
               (GW14, SHA14, ROOT / "gw14-checked-receipts.zip"))
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    markets = load_markets(sources, profile)
    initial, paths, excluded = plan(markets)
    # Checked target outcomes are first opened after every policy action is fixed.
    evidence = {}
    for index, (snapshot, _, _, digest, checked) in enumerate(markets):
        receipts = read_checked(checked)
        evidence[snapshot.week] = {"origin_sha256": digest,
                                   "outcomes_sha256": {k: v.digest for k, (_, v) in receipts.items()}}
        for mode, permit_revision in MODES.items():
            labels = checked_fixture_outcomes(snapshot, receipts, audit_same_round_kickoff_revision=permit_revision)
            for rows in paths.values():
                rows[index][mode] = score(rows[index], labels)
    net = {name: {mode: (sum(row[mode]["points"] for row in rows)
                         if all("points" in row[mode] for row in rows) else None) for mode in MODES}
           for name, rows in paths.items()}
    return {
        "classification": "Two checked archived markets, retrospectively selected from one hypothetical draft",
        "initial": asdict(initial), "evidence": evidence, "paths": paths,
        "excluded": excluded, "cumulative_net": net,
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
