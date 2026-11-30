"""Forecast and search actual transfer sequences from one deadline snapshot."""

from dataclasses import dataclass, replace

from fpl_engine.chips import Chip, ChipDecision, ChipRules, ChipState, allocate_chips, chip_options
from fpl_engine.forecast import Forecast, HORIZONS, forecast
from fpl_engine.transfers import NoLegalPlan, SquadState, TransferDecision, optimize


@dataclass(frozen=True)
class Sequence:
    weeks: tuple[TransferDecision, ...]
    net_expected_points: float


def plan_sequence(
    forecasts: tuple[Forecast, ...],
    state: SquadState,
    horizon: int,
    *,
    beam_width: int = 4,
    free_transfer_cap: int = 5,
    hit_cost: int = 4,
    max_transfers: int = 15,
) -> Sequence:
    """Search weekly alternatives at market prices known at the origin.

    The beam considers hold, free-only, and paid plans using immediate and
    remaining-horizon scores. Future prices and eligibility are held fixed.
    The search compares feasible sequences and can miss the global optimum.
    """
    if not 1 <= horizon <= max(HORIZONS) or beam_width < 1:
        raise ValueError("Unsupported horizon or beam width")
    if any(len(entry.weekly_points) < horizon for entry in forecasts):
        raise ValueError("Forecasts must cover the full planning horizon")
    beam = [(Sequence((), 0.0), state)]
    for week in range(horizon):
        remaining = horizon - week
        projected = tuple(
            replace(entry, weekly_points=entry.weekly_points[week:horizon])
            for entry in forecasts
        )
        points = {entry.player.player_id: entry.weekly_points[0] for entry in projected}
        next_beam = {}
        for sequence, current in beam:
            options = {(1, 0), (1, 15), (remaining, 15), (remaining, min(current.free_transfers, 15))}
            for window, limit in sorted(options):
                try:
                    choice = optimize(
                        projected, current, window, max_transfers=min(limit, max_transfers),
                        free_transfer_cap=free_transfer_cap, hit_cost=hit_cost,
                    )
                except NoLegalPlan:
                    continue
                lineup = choice.weekly_lineups[:1]
                net = sum(points[player] for player in lineup[0]) - choice.hit_points
                choice = replace(choice, weekly_lineups=lineup, net_expected_points=net)
                candidate = Sequence(sequence.weeks + (choice,), sequence.net_expected_points + net)
                previous = next_beam.get(choice.state)
                if previous is None or sequence_rank((candidate, choice.state)) > sequence_rank((previous, choice.state)):
                    next_beam[choice.state] = candidate
        if not next_beam:
            raise NoLegalPlan(f"No feasible lineup at planning step {week + 1}")
        beam = sorted(((seq, state) for state, seq in next_beam.items()),
                      key=sequence_rank, reverse=True)[:beam_width]
    return beam[0][0]


def sequence_rank(option: tuple[Sequence, SquadState]) -> tuple[float, int, int]:
    sequence, state = option
    return sequence.net_expected_points, state.free_transfers, state.bank_tenths


def plan_deadline(
    state: SquadState, horizon: int, *, beam_width: int = 4,
    free_transfer_cap: int = 5, hit_cost: int = 4, **snapshot,
) -> Sequence:
    """Build forecasts from one snapshot and optimize using only those forecasts."""
    return plan_sequence(
        forecast(**snapshot), state,
        min(horizon, snapshot.get("final_week", 38) - snapshot["start_week"] + 1),
        beam_width=beam_width,
        free_transfer_cap=free_transfer_cap, hit_cost=hit_cost,
    )


@dataclass(frozen=True)
class ChipPlan:
    first: ChipDecision
    schedule: tuple[tuple[int, Chip], ...]


def plan_chips(
    forecasts: tuple[Forecast, ...], state: SquadState, start_week: int, horizon: int,
    *, rules: ChipRules, inventory: ChipState, beam_width: int = 4,
    free_transfer_cap: int = 5, hit_cost: int = 4, allocation_weeks: int | None = None,
    max_transfers: int = 15,
) -> ChipPlan:
    """Use one origin's forecasts to allocate chips along a no-chip trajectory.

    Only the first move can be committed. Future chip gains use an independent
    fixed-squad scoring proxy at each point on the baseline transfer sequence.
    """
    weeks = len(forecasts[0].weekly_points) if forecasts else 0
    if not weeks or any(len(item.weekly_points) != weeks for item in forecasts):
        raise ValueError("Chip planning requires a common nonempty forecast window")
    if allocation_weeks is not None and not 1 <= allocation_weeks <= weeks:
        raise ValueError("Chip allocation window must fit the forecast")
    settings = {"free_transfer_cap": free_transfer_cap, "hit_cost": hit_cost,
                "max_transfers": max_transfers}
    opportunities, current_options = {}, {}
    first = None
    for offset in range(allocation_weeks or weeks):
        window = min(horizon, weeks - offset)
        projected = tuple(replace(entry, weekly_points=entry.weekly_points[offset:])
                          for entry in forecasts)
        normal = plan_sequence(projected, state, window, beam_width=beam_width, **settings).weeks[0]
        week = start_week + offset
        if first is None:
            first = ChipDecision(normal, None, inventory, normal.state, normal.net_expected_points)
        if any(allowance.first_week <= week <= allowance.last_week for allowance in rules.allowances):
            baseline, *options = chip_options(
                projected, state, inventory, rules, week, window, **settings,
            )
            for option in options:
                opportunities[week, option.chip] = option.expected_points - baseline.expected_points
                if offset == 0:
                    current_options[option.chip] = option
        state = normal.state
    schedule = allocate_chips(rules, inventory, opportunities)
    if schedule and schedule[0][0] == start_week:
        first = current_options[schedule[0][1]]
    return ChipPlan(first, schedule)
