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
    free_hit_min_gap: int = 1

    def __post_init__(self):
        if self.free_hit_min_gap < 1:
            raise ValueError("Free Hit gap must be at least one gameweek")
        for index, window in enumerate(self.allowances):
            if not 1 <= window.first_week <= window.last_week or window.count < 1:
                raise ValueError("Invalid chip allowance")
            if any(
                other.chip == window.chip
                and window.first_week <= other.last_week
                and other.first_week <= window.last_week
                for other in self.allowances[:index]
            ):
                raise ValueError("Overlapping allowances for the same chip")


@dataclass(frozen=True)
class ChipState:
    played: tuple[tuple[int, Chip], ...] = ()

    def __post_init__(self):
        weeks = tuple(week for week, _ in self.played)
        if weeks != tuple(sorted(set(weeks))) or any(week < 1 for week in weeks):
            raise ValueError("Chip ledger gameweeks must be positive, unique and chronological")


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
    if chip == Chip.FREE_HIT and violates_free_hit_gap(rules, inventory, week):
        raise ValueError("Free Hit falls within the restricted gap")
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


def violates_free_hit_gap(rules: ChipRules, inventory: ChipState, week: int) -> bool:
    return any(
        chip == Chip.FREE_HIT and abs(week - previous) < rules.free_hit_min_gap
        for previous, chip in inventory.played
    )


@dataclass(frozen=True)
class ChipDecision:
    transfer: TransferDecision
    chip: Chip | None
    inventory: ChipState
    carried: SquadState
    expected_points: float


def chip_options(forecasts, state, inventory, rules, week, horizon, *, free_transfer_cap=5, hit_cost=4, max_transfers=15, free_only=False, joint_lineup=True, include_captain=False,
                 include_future_captains=False):
    """Compare a normal move with legal chip uses at this deadline.

    Scores include projected immediate bench/captain bonuses and value the
    resulting permanent squad over the supplied horizon. Bench Boost and
    Triple Captain reoptimize the squad and XI. Prices are frozen.
    """
    parameters = {"free_transfer_cap": free_transfer_cap, "hit_cost": hit_cost,
                  "include_captain": include_captain,
                  "include_future_captains": include_future_captains,
                  "max_transfers": min(max_transfers, state.free_transfers) if free_only else max_transfers}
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
    if violates_free_hit_gap(rules, inventory, week):
        available.discard(Chip.FREE_HIT)

    for chip in sorted(available):
        choice = normal
        value = normal.net_expected_points
        if chip in (Chip.BENCH_BOOST, Chip.TRIPLE_CAPTAIN) and not joint_lineup:
            points = {forecast.player.player_id: forecast.weekly_points[0] for forecast in forecasts}
            lineup = choice.weekly_lineups[0]
            if chip == Chip.BENCH_BOOST:
                bench = set(dict(choice.state.purchase_prices)) - set(lineup)
                if any(points[player] is None for player in bench):
                    continue
                value += sum(points[player] for player in bench)
            else:
                value += max(points[player] for player in lineup)
        elif chip in (Chip.BENCH_BOOST, Chip.TRIPLE_CAPTAIN):
            try:
                choice = optimize(
                    forecasts, state, horizon, **parameters,
                    bench_boost=chip == Chip.BENCH_BOOST,
                    extra_captain=chip == Chip.TRIPLE_CAPTAIN,
                )
            except NoLegalPlan:
                continue
            value = choice.net_expected_points
        else:
            unlimited = replace(state, free_transfers=15)
            window = 1 if chip == Chip.FREE_HIT else horizon
            choice = optimize(forecasts, unlimited, window, free_transfer_cap=15,
                              hit_cost=hit_cost, max_transfers=max_transfers, include_captain=include_captain,
                              include_future_captains=include_future_captains)
            value = choice.net_expected_points
            if chip == Chip.FREE_HIT and horizon > 1:
                restored = state if rules.preserve_saved_transfers else replace(state, free_transfers=1)
                future = tuple(replace(f, weekly_points=f.weekly_points[1:]) for f in forecasts)
                try:
                    continuation = optimize(future, restored, horizon - 1, **parameters)
                except NoLegalPlan:
                    continue
                value += continuation.net_expected_points
        ledger, carried = apply_chip(rules, inventory, week, chip, state, choice)
        options.append(ChipDecision(choice, chip, ledger, carried, value))
    return tuple(options)


def allocate_chips(
    rules: ChipRules, inventory: ChipState, opportunities: dict[tuple[int, Chip], float],
) -> tuple[tuple[int, Chip], ...]:
    """Allocate at most one chip per week against origin-forecast uplifts.

    Uplifts are incremental to a common no-chip baseline. The assignment
    assumes they are independent, so squad changes that affect later chip
    values require recomputing the opportunities at the next deadline.
    """
    from math import isfinite
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    last = inventory.played[-1][0] if inventory.played else 0
    candidates = []
    for (week, chip), uplift in sorted(opportunities.items()):
        if not isfinite(uplift):
            raise ValueError("Chip uplift must be finite")
        if (week <= last or uplift <= 0
                or chip == Chip.FREE_HIT and violates_free_hit_gap(rules, inventory, week)):
            continue
        windows = [index for index, window in enumerate(rules.allowances)
                   if window.chip == chip and window.first_week <= week <= window.last_week]
        if len(windows) > 1:
            raise ValueError("Ambiguous chip allowance windows")
        if windows:
            candidates.append((week, chip, uplift, windows[0]))
    if not candidates:
        return ()

    rows = [[int(week == entry[0]) for entry in candidates]
            for week in sorted({entry[0] for entry in candidates})]
    upper = [1] * len(rows)
    for index, window in enumerate(rules.allowances):
        rows.append([int(index == entry[3]) for entry in candidates])
        used = sum(chip == window.chip and window.first_week <= week <= window.last_week
                   for week, chip in inventory.played)
        upper.append(max(0, window.count - used))
    free_hits = [(i, week) for i, (week, chip, _, _) in enumerate(candidates)
                 if chip == Chip.FREE_HIT]
    for left, (i, week) in enumerate(free_hits):
        for j, later in free_hits[left + 1:]:
            if later - week >= rules.free_hit_min_gap:
                break
            rows.append([int(index in (i, j)) for index in range(len(candidates))])
            upper.append(1)
    result = milp(
        -np.array([entry[2] for entry in candidates]),
        integrality=np.ones(len(candidates)), bounds=Bounds(0, 1),
        constraints=LinearConstraint(rows, 0, upper), options={"mip_rel_gap": 0.0},
    )
    if not result.success:
        raise RuntimeError(f"Chip allocation failed: {result.message}")
    return tuple((week, chip) for (week, chip, _, _), chosen in zip(candidates, result.x)
                 if chosen > 0.5)


@dataclass(frozen=True)
class SeasonRules:
    """A season profile supplied from independently checked rules evidence."""

    season: str
    source: str
    final_week: int
    free_transfer_cap: int
    hit_cost: int
    chips: ChipRules

    def __post_init__(self):
        if not self.season.strip() or not self.source.strip():
            raise ValueError("Season rules require a season and source")
        if min(self.final_week, self.free_transfer_cap, self.hit_cost) < 1:
            raise ValueError("Season weeks and transfer settings must be positive")
        if any(window.last_week > self.final_week for window in self.chips.allowances):
            raise ValueError("Chip allowance extends past the final gameweek")
