"""Apply configured chip inventory and squad persistence rules."""

from dataclasses import dataclass, replace
from enum import StrEnum

from fpl_engine.transfers import NoLegalPlan, SquadState, TransferDecision, optimize


class Chip(StrEnum):
    WILDCARD = "wildcard"
    FREE_HIT = "free_hit"
    BENCH_BOOST = "bench_boost"
    TRIPLE_CAPTAIN = "triple_captain"


@dataclass(frozen=True)
class Allowance:
    chip: Chip
    first_week: int
    last_week: int
    count: int = 1


@dataclass(frozen=True)
class ChipRules:
    allowances: tuple[Allowance, ...]
    preserve_saved_transfers: bool


@dataclass(frozen=True)
class ChipState:
    played: tuple[tuple[int, Chip], ...] = ()


def apply_chip(
    rules: ChipRules,
    inventory: ChipState,
    week: int,
    chip: Chip,
    original: SquadState,
    proposed: TransferDecision,
) -> tuple[ChipState, SquadState]:
    """Validate a chip use and return the state carried into the next week.

    The active game's squad is the proposed squad. Wildcard and free hit
    plans must be generated without hits. Rule windows are supplied by the
    caller from season-specific sources.
    """
    if inventory.played and week <= inventory.played[-1][0]:
        raise ValueError("Chip uses must be in chronological order and unique by week")
    windows = [
        window for window in rules.allowances
        if window.chip == chip and window.first_week <= week <= window.last_week
    ]
    if len(windows) != 1:
        raise ValueError("Chip requires one matching allowance window")
    window = windows[0]
    used = sum(
        past_chip == chip and window.first_week <= past_week <= window.last_week
        for past_week, past_chip in inventory.played
    )
    if used >= window.count:
        raise ValueError("Chip allowance exhausted")

    carried = proposed.state
    if chip in (Chip.WILDCARD, Chip.FREE_HIT):
        if proposed.hit_points:
            raise ValueError("Wildcard and free hit decisions must have zero hits")
        free_transfers = original.free_transfers if rules.preserve_saved_transfers else 1
        carried = replace(
            original if chip == Chip.FREE_HIT else proposed.state,
            free_transfers=free_transfers,
        )
    return ChipState(inventory.played + ((week, chip),)), carried


@dataclass(frozen=True)
class ChipDecision:
    transfer: TransferDecision
    chip: Chip | None
    inventory: ChipState
    carried: SquadState
    expected_points: float


def chip_options(forecasts, state, inventory, rules, week, horizon, *, free_transfer_cap=5, hit_cost=4):
    """Compare a normal move with legal chip uses at this deadline.

    Scores include projected immediate bench/captain bonuses and value the
    resulting permanent squad over the supplied horizon. Prices are frozen.
    This enumerates chip types, rather than all possible chip-specific XIs.
    """
    parameters = {"free_transfer_cap": free_transfer_cap, "hit_cost": hit_cost}
    normal = optimize(forecasts, state, horizon, **parameters)
    options = [ChipDecision(normal, None, inventory, normal.state, normal.net_expected_points)]
    if inventory.played and week <= inventory.played[-1][0]:
        raise ValueError("Chip options require an unused chronological gameweek")
    available = {
        window.chip for window in rules.allowances
        if window.first_week <= week <= window.last_week
        and sum(past == window.chip and window.first_week <= w <= window.last_week
                for w, past in inventory.played) < window.count
    }
    points = {f.player.player_id: f.weekly_points[0] for f in forecasts}

    for chip in sorted(available):
        choice = normal
        value = normal.net_expected_points
        if chip == Chip.BENCH_BOOST:
            bench = set(dict(choice.state.purchase_prices)) - set(choice.weekly_lineups[0])
            if any(points[player] is None for player in bench):
                continue
            value += sum(points[player] for player in bench)
        elif chip == Chip.TRIPLE_CAPTAIN:
            value += max(points[player] for player in choice.weekly_lineups[0])
        else:
            unlimited = replace(state, free_transfers=15)
            window = 1 if chip == Chip.FREE_HIT else horizon
            choice = optimize(forecasts, unlimited, window, free_transfer_cap=15, hit_cost=hit_cost)
            value = choice.net_expected_points
            if chip == Chip.FREE_HIT and horizon > 1:
                future = tuple(replace(f, weekly_points=f.weekly_points[1:]) for f in forecasts)
                try:
                    continuation = optimize(future, state, horizon - 1, **parameters)
                except NoLegalPlan:
                    continue
                value += continuation.net_expected_points
        ledger, carried = apply_chip(rules, inventory, week, chip, state, choice)
        options.append(ChipDecision(choice, chip, ledger, carried, value))
    return tuple(options)
