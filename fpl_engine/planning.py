"""Forecast and search actual transfer sequences from one deadline snapshot."""

from dataclasses import dataclass, replace

from fpl_engine.chips import Chip, ChipDecision, ChipRules, ChipState, SeasonRules, allocate_chips, chip_options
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
    free_only: bool = False,
    include_captain: bool = False,
    include_future_captains: bool = False,
) -> Sequence:
    """Search weekly alternatives at market prices known at the origin.

    The beam considers hold, free-only, and paid plans using immediate and
    remaining-horizon scores. Future prices and eligibility are held fixed.
    The search compares feasible sequences and can miss the global optimum.
    The opt-in captain proxy uses the highest expected starter score.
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
            raw_options = {(1, 0), (1, 15), (remaining, 15),
                           (remaining, min(current.free_transfers, 15))}
            cap = min(max_transfers, current.free_transfers if free_only else 15)
            options = dict.fromkeys((window, min(limit, cap)) for window, limit in sorted(raw_options))
            for window, limit in options:
                try:
                    choice = optimize(
                        projected, current, window, max_transfers=limit,
                        free_transfer_cap=free_transfer_cap, hit_cost=hit_cost,
                        include_captain=include_captain,
                        include_future_captains=include_future_captains,
                    )
                except NoLegalPlan:
                    continue
                lineup = choice.weekly_lineups[:1]
                lineup_points = [points[player] for player in lineup[0]]
                net = sum(lineup_points) - choice.hit_points
                if include_captain:
                    net += max(lineup_points)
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
    free_only: bool = False,
    joint_lineup: bool = True,
    captain_aware: bool = False,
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
    settings.update(include_captain=captain_aware, include_future_captains=captain_aware)
    opportunities, current_options = {}, {}
    first = None
    for offset in range(allocation_weeks or weeks):
        window = min(horizon, weeks - offset)
        projected = tuple(replace(entry, weekly_points=entry.weekly_points[offset:])
                          for entry in forecasts)
        normal = plan_sequence(projected, state, window, beam_width=beam_width, free_only=free_only, **settings).weeks[0]
        week = start_week + offset
        if first is None:
            first = ChipDecision(normal, None, inventory, normal.state, normal.net_expected_points)
        if any(allowance.first_week <= week <= allowance.last_week for allowance in rules.allowances):
            baseline, *options = chip_options(
                projected, state, inventory, rules, week, window, free_only=free_only,
                joint_lineup=joint_lineup, **settings,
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


def season_rollout(
    forecasts: tuple[Forecast, ...], initial: SquadState, start_week: int, horizon: int,
    rules: SeasonRules, inventory: ChipState, *, max_transfers: int = 15, beam_width: int = 4,
    captain_aware: bool = False,
) -> dict:
    """Carry actual hypothetical squad and chip state across a fixed-origin season path."""
    settings = {"free_transfer_cap": rules.free_transfer_cap, "hit_cost": rules.hit_cost,
                "max_transfers": max_transfers}
    allocation = plan_chips(
        forecasts, initial, start_week, horizon, rules=rules.chips, inventory=inventory,
        beam_width=beam_width, captain_aware=captain_aware, **settings,
    )
    settings.update(include_captain=captain_aware, include_future_captains=captain_aware)
    schedule = dict(allocation.schedule)
    state = initial
    rows = []
    weeks = len(forecasts[0].weekly_points)
    for offset in range(weeks):
        week = start_week + offset
        length = min(horizon, weeks - offset)
        projected = tuple(replace(entry, weekly_points=entry.weekly_points[offset:])
                          for entry in forecasts)
        planned = schedule.get(week)
        choice = None
        if planned is not None:
            choice = next((option for option in chip_options(
                projected, state, inventory, rules.chips, week, length, **settings,
            ) if option.chip == planned), None)
        if choice is None:
            transfer = plan_sequence(
                projected, state, length, beam_width=beam_width, **settings,
            ).weeks[0]
            state, chip = transfer.state, None
        else:
            transfer, state, inventory, chip = choice.transfer, choice.carried, choice.inventory, choice.chip
        points = {entry.player.player_id: entry.weekly_points[0] for entry in projected}
        lineup = transfer.weekly_lineups[0]
        credited = tuple(dict(transfer.state.purchase_prices)) if chip == Chip.BENCH_BOOST else lineup
        bonus = max(points[player] for player in lineup) * (2 if chip == Chip.TRIPLE_CAPTAIN else 1)
        gross = sum(points[player] for player in credited) + bonus
        rows.append({
            "week": week, "projected_gross": gross, "hits": transfer.hit_points,
            "projected_net": gross - transfer.hit_points, "captain_bonus_proxy": bonus,
            "planned_chip": planned, "chip": chip, "transfers": len(transfer.incoming),
            "bank_tenths": state.bank_tenths, "free_transfers": state.free_transfers,
        })
    return {
        "weeks": rows, "projected_net": sum(row["projected_net"] for row in rows),
        "projected_gross": sum(row["projected_gross"] for row in rows),
        "hits": sum(row["hits"] for row in rows),
    }
