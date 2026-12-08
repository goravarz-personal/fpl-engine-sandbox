"""Offline forecast-packet market and lineup qualification."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from io import BytesIO
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fpl_engine.input_archive import read_input_archive
from fpl_engine.manager import manual_state
from fpl_engine.recommend import rules_from
from fpl_engine.scoring import Outcome, legal_formation
from fpl_engine.transfers import SQUAD_COUNTS, sale_price
from research.tools.full_forecast_packet import verify


def market_matches(candidate, player):
    return candidate == {
        "player_id": player.player_id, "club": player.club, "position": player.position,
        "price_tenths": player.price_tenths, "buyable": player.buyable,
        "official_next_chance": player.next_availability,
    }


def valid_squad(roster, market):
    return (len(roster) == 15 and all(pid in market for pid in roster)
            and Counter(market[pid].position for pid in roster) == SQUAD_COUNTS
            and max(Counter(market[pid].club for pid in roster).values(), default=0) <= 3)


def qualify_decision(plan, mode, horizon, prices, state, rules, market, vector):
    owned = prices.keys()
    incoming, outgoing = set(plan["in"]), set(plan["out"])
    if (not incoming <= market.keys() - owned or not outgoing <= owned
            or len(incoming) != len(outgoing) or len(plan["in"]) != len(incoming)
            or len(plan["out"]) != len(outgoing) or any(not market[pid].buyable for pid in incoming)):
        raise ValueError("Frozen transfer action does not reconcile to ownership")
    allowance = {"hold": 0, "free": state.free_transfers, "allow_one_hit": state.free_transfers + 1}[mode]
    bank = state.bank_tenths + sum(sale_price(prices[pid], market[pid].price_tenths) for pid in outgoing)
    bank -= sum(market[pid].price_tenths for pid in incoming)
    saved = min(rules.free_transfer_cap, max(0, state.free_transfers - len(incoming)) + 1)
    hits = max(0, len(incoming) - state.free_transfers) * rules.hit_cost
    if (len(incoming) > allowance or bank < 0 or
            (plan["bank_tenths"], plan["free_transfers"], plan["hits"]) != (bank, saved, hits)):
        raise ValueError("Frozen transfer deduction, bank or rollover does not reconcile")
    roster = (owned - outgoing) | incoming
    if not valid_squad(roster, market):
        raise ValueError("Frozen roster violates position or club limits")
    roles = {pid: Outcome(market[pid].position, 0, False) for pid in roster}
    lineups = plan["weekly_xi"]
    if len(lineups) != horizon or lineups[0] != plan["xi"]:
        raise ValueError("Frozen lineups do not match the decision horizon")
    for offset, xi in enumerate(lineups):
        if (len(xi) != 11 or len(set(xi)) != 11 or not set(xi) <= roster
                or not legal_formation(tuple(xi), roles) or any(vector[str(pid)][offset] is None for pid in xi)):
            raise ValueError("Frozen XI has invalid formation or unsupported players")
    xi, bench = set(plan["xi"]), plan["bench"]
    if (len(bench) != 4 or set(bench) != roster - xi or
            market[bench[0]].position != "GK" or
            {plan["captain"], plan["vice"]} - xi or plan["captain"] == plan["vice"]):
        raise ValueError("Frozen bench or armbands are invalid")


def qualify_calendar(vectors, snapshot, market):
    calendar = defaultdict(dict)
    for fixture in snapshot.fixtures:
        for club in (fixture.home, fixture.away):
            calendar[club, fixture.week][fixture.fixture_id] = fixture
    for row in vectors["candidate_pool"]:
        pid = row["player_id"]
        player = market[pid]
        for slot in vectors["fixture_vectors"][str(pid)]:
            week = slot["week"]
            expected = calendar[player.club, week]
            entries = slot["fixtures"]
            if (len(entries) != len(expected) or {f["fixture_id"] for f in entries} != expected.keys()
                    or slot["calendar_covered"] is not (week in snapshot.covered_weeks)):
                raise ValueError("Frozen fixture slots do not match the checked source calendar")
            for entry in entries:
                actual = expected[entry["fixture_id"]]
                kickoff = datetime.fromisoformat(entry["kickoff"]) if entry["kickoff"] is not None else None
                home = player.club == actual.home
                if (kickoff != actual.kickoff_at or entry["venue"] != ("home" if home else "away")
                        or entry["opponent"] != (actual.away if home else actual.home)
                        or entry["points"].keys() != vectors["full_vectors"].keys()):
                    raise ValueError("Frozen slot kickoff, opponent, venue or forecast arms differ")
            for model, pool in vectors["full_vectors"].items():
                values = [entry["points"][model] for entry in entries]
                if any(v is not None and (type(v) not in (float, int) or not math.isfinite(v)) for v in values):
                    raise ValueError("Invalid forecast points for one fixture")
                if values and all(v is not None for v in values):
                    total = pool[str(pid)][week - snapshot.week]
                    if type(total) not in (float, int) or not math.isclose(sum(values), total, rel_tol=0, abs_tol=1e-9):
                        raise ValueError("Frozen fixture points and round total differ")


def qualify(packet):
    """Cross-check a schema 2 packet without asserting authorization or a seal."""
    manifest = verify(packet)
    if manifest["schema"] != 2:
        raise ValueError("Market qualification requires native fixture slots")
    with ZipFile(BytesIO(packet)) as archive, TemporaryDirectory() as directory:
        def read(name):
            return json.loads(archive.read(f"{name}.json"))

        origin = Path(directory) / "inputs.zip"
        origin.write_bytes(archive.read("inputs.zip"))
        snapshot, receipts = read_input_archive(origin, manifest["sha256"]["inputs.zip"])
        vectors, resources, profile = read("forecasts"), read("resources"), read("rules")
    if (snapshot.season, snapshot.week, snapshot.deadline) != (
        manifest["season"], manifest["week"], datetime.fromisoformat(manifest["deadline"])
    ) or (resources["current_gameweek"], profile["season"]) != (snapshot.week, snapshot.season):
        raise ValueError("Frozen market, resources and rule origins differ")
    bootstrap = json.loads(receipts["raw_bootstrap"][0])
    rules = rules_from(profile, bootstrap)
    state, _ = manual_state(resources, rules, snapshot.week)
    prices = dict(state.purchase_prices)
    market = {p.player_id: p for p in snapshot.players}
    pool = vectors["candidate_pool"]
    if ({row["player_id"] for row in pool} != market.keys()
            or not all(market_matches(row, market[row["player_id"]]) for row in pool)
            or not valid_squad(prices.keys(), market)):
        raise ValueError("Frozen market or initial ownership violates archived data")
    quote = resources.get("selling_prices")
    if quote is not None and any(pid not in prices or sale_price(prices[pid], market[pid].price_tenths) != value
                                 for pid, value in quote):
        raise ValueError("Frozen sale basis differs from recorded sale price")
    qualify_calendar(vectors, snapshot, market)
    all_vectors = vectors["full_vectors"]
    if any(value is not None and (type(value) not in (float, int) or not math.isfinite(value))
           for vector in all_vectors.values() for line in vector.values() for value in line):
        raise ValueError("Invalid frozen forecast number")
    if vectors["decisions"].keys() != {"1", "3", "5"}:
        raise ValueError("Decision packet does not cover the approved horizons")
    total = 0
    for length, decisions in vectors["decisions"].items():
        expected = {f"{model}_{mode}": (model, mode) for model in all_vectors
                    for mode in ("hold", "free", "allow_one_hit")
                    if mode != "allow_one_hit" or (length != "1" and model in {"recent_five", "outfield"})}
        if decisions.keys() != expected.keys():
            raise ValueError("Frozen decision arms are not fully matched")
        for label, plan in decisions.items():
            model, mode = expected[label]
            qualify_decision(plan, mode, int(length), prices, state, rules, market, all_vectors[model])
            total += 1
    return {"status": "qualified_offline_structure_only", "season": snapshot.season, "week": snapshot.week,
            "candidate_count": len(pool), "decision_count": total, "models": sorted(all_vectors),
            "authorization_asserted": False, "independent_publication_asserted": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    print(json.dumps(qualify(parser.parse_args().packet.read_bytes()), sort_keys=True, indent=2))
