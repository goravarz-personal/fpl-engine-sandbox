"""Apply configured chip inventory and squad persistence rules."""

from dataclasses import dataclass, replace
from enum import StrEnum

from fpl_engine.transfers import SquadState, TransferDecision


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
