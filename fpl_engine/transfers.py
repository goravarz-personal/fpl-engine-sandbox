"""Optimize today's transfers over a fixed post-transfer squad horizon."""

from dataclasses import dataclass
from math import isfinite

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from fpl_engine.forecast import Forecast, HORIZONS

SQUAD_COUNTS = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}
XI_MINIMUM = {"GK": 1, "DEF": 3, "MID": 2, "FWD": 1}
XI_MAXIMUM = {"GK": 1, "DEF": 5, "MID": 5, "FWD": 3}


class NoLegalPlan(ValueError):
    """The available candidate pool cannot produce a legal lineup."""


@dataclass(frozen=True)
class SquadState:
    purchase_prices: tuple[tuple[int, int], ...]
    bank_tenths: int
    free_transfers: int


@dataclass(frozen=True)
class TransferDecision:
    incoming: tuple[int, ...]
    outgoing: tuple[int, ...]
    state: SquadState
    hit_points: int
    weekly_lineups: tuple[tuple[int, ...], ...]
    net_expected_points: float


def sale_price(paid: int, market: int) -> int:
    return min(market, paid + max(0, market - paid) // 2)


def draft_squad(forecasts: tuple[Forecast, ...], budget_tenths: int, *,
                policy: str = "projected") -> SquadState:
    """Select an initial hypothetical squad with no existing ownership."""
    if policy not in {"projected", "budget_hold"}:
        raise ValueError("Unknown draft policy")
    decision = optimize(
        forecasts, SquadState((), budget_tenths, 15), 1,
        free_transfer_cap=15, _draft=True, _minimize_draft_cost=policy == "budget_hold",
    )
    return SquadState(decision.state.purchase_prices, decision.state.bank_tenths, 1)


def optimize(
    forecasts: tuple[Forecast, ...],
    state: SquadState,
    horizon: int,
    *,
    free_transfer_cap: int = 5,
    hit_cost: int = 4,
    max_transfers: int = 15,
    _draft: bool = False,
    _minimize_draft_cost: bool = False,
    bench_boost: bool = False,
    extra_captain: bool = False,
    include_captain: bool = False,
    include_future_captains: bool = False,
    require_roster: frozenset[int] = frozenset(),
    exclude_roster: frozenset[int] = frozenset(),
) -> TransferDecision:
    """Plan the current deadline using a frozen squad and projected XI each week.

    Run again at the following deadline with the returned state and new captures.
    The base objective includes starting XI points and today's hits. Chip
    modes can replace first-week XI points with full squad points or add
    one extra captain score. Opt in to include standard first-week captain
    points, and optionally to include standard captain points in later
    weeks. The extra first-week copy handles Triple Captain.
    Autosubs and vice cover are settled separately.
    """
    paid = dict(state.purchase_prices)
    players = [entry.player for entry in forecasts]
    ids = [player.player_id for player in players]
    n = len(players)
    if (require_roster & exclude_roster
            or not (require_roster | exclude_roster) <= set(ids)):
        raise ValueError("Roster constraints require distinct known players")
    owned_count = 0 if _draft else 15
    if len(paid) != owned_count or len(state.purchase_prices) != owned_count or not paid.keys() <= set(ids):
        raise ValueError("Provide 15 unique owned players and their market prices")
    if not 1 <= horizon <= max(HORIZONS) or len(set(ids)) != n:
        raise ValueError("Unsupported horizon or duplicate player")
    if (
        not 0 <= state.free_transfers <= free_transfer_cap
        or free_transfer_cap < 1 or hit_cost < 1 or state.bank_tenths < 0
        or not 0 <= max_transfers <= 15
        or any(player.position not in SQUAD_COUNTS or player.price_tenths <= 0 for player in players)
        or any(price <= 0 for price in paid.values())
    ):
        raise ValueError("Invalid squad, prices or transfer rules")
    owned = [i for i, player_id in enumerate(ids) if player_id in paid]
    market = [player.price_tenths for player in players]
    sale = {i: sale_price(paid[ids[i]], market[i]) for i in owned}
    new = [i for i, player_id in enumerate(ids) if player_id not in paid]
    points = [entry.weekly_points[:horizon] for entry in forecasts]
    if any(len(row) != horizon or any(value is not None and not isfinite(value) for value in row) for row in points):
        raise ValueError("Provide a full horizon of finite scores or missing values")

    captain_start = n * (horizon + 1)
    captain_copies = [int(extra_captain) + int(include_captain)]
    captain_copies.extend([int(include_future_captains)] * (horizon - 1))
    captain_weeks = [(week, copies) for week, copies in enumerate(captain_copies) if copies]
    hit = captain_start + n * len(captain_weeks)
    objective = np.zeros(hit + 1)
    upper = np.ones(hit + 1)
    for i in new:
        if not players[i].buyable:
            upper[i] = 0
    upper[hit] = 15
    objective[hit] = hit_cost
    row_indices, col_indices, coefficients = [], [], []
    lower_limits, upper_limits = [], []

    def constrain(entries, low, high):
        for column, value in entries:
            row_indices.append(len(lower_limits))
            col_indices.append(column)
            coefficients.append(value)
        lower_limits.append(low)
        upper_limits.append(high)

    for i, player_id in enumerate(ids):
        if player_id in require_roster:
            constrain(((i, 1),), 1, 1)
        elif player_id in exclude_roster:
            upper[i] = 0

    positions = {
        position: [i for i, player in enumerate(players) if player.position == position]
        for position in SQUAD_COUNTS
    }
    for position, indices in positions.items():
        quota = SQUAD_COUNTS[position]
        constrain(((i, 1) for i in indices), quota, quota)
    clubs: dict[int, list[int]] = {}
    for i, player in enumerate(players):
        clubs.setdefault(player.club, []).append(i)
    for indices in clubs.values():
        constrain(((i, 1) for i in indices), 0, 3)
    constrain(
        ((i, sale.get(i, market[i])) for i in range(n)),
        0, state.bank_tenths + sum(sale.values()),
    )
    constrain(((i, 1) for i in new), 0, max_transfers)
    constrain([(i, 1) for i in new] + [(hit, -1)], -np.inf, state.free_transfers)

    for week in range(horizon):
        offset = n * (week + 1)
        constrain(((offset + i, 1) for i in range(n)), 11, 11)
        for position, indices in positions.items():
            constrain(
                ((offset + i, 1) for i in indices),
                XI_MINIMUM[position], XI_MAXIMUM[position],
            )
        for i, row in enumerate(points):
            x = offset + i
            constrain(((x, 1), (i, -1)), -np.inf, 0)
            if row[week] is None:
                upper[x] = 0
            elif week or not bench_boost:
                objective[x] = -row[week]
            if week == 0 and bench_boost:
                if row[0] is None:
                    upper[i] = 0
                else:
                    objective[i] = -row[0]
    for block, (week, copies) in enumerate(captain_weeks):
        offset = captain_start + n * block
        lineup_offset = n * (week + 1)
        constrain(((offset + i, 1) for i in range(n)), 1, 1)
        for i, row in enumerate(points):
            constrain(((offset + i, 1), (lineup_offset + i, -1)), -np.inf, 0)
            if row[week] is not None:
                objective[offset + i] = -row[week] * copies

    if _minimize_draft_cost:
        objective[:] = 0
        objective[:n] = market

    matrix = coo_matrix(
        (coefficients, (row_indices, col_indices)), shape=(len(lower_limits), hit + 1)
    ).tocsc()
    result = milp(
        objective, integrality=np.ones(hit + 1), bounds=Bounds(0, upper),
        constraints=LinearConstraint(matrix, lower_limits, upper_limits),
        options={"mip_rel_gap": 0.0},
    )
    if result.status == 2:
        raise NoLegalPlan(result.message)
    if not result.success:
        raise RuntimeError(f"Transfer optimization failed: {result.message}")

    # Among equally scoring plans, retain free transfers for the next deadline.
    transfer_objective = np.zeros(hit + 1)
    transfer_objective[new] = 1
    tied = milp(
        transfer_objective, integrality=np.ones(hit + 1), bounds=Bounds(0, upper),
        constraints=[
            LinearConstraint(matrix, lower_limits, upper_limits),
            LinearConstraint(objective, -np.inf, result.fun + 1e-8),
        ],
        options={"mip_rel_gap": 0.0},
    )
    if not tied.success:
        raise ValueError(f"Could not resolve tied transfer plans: {tied.message}")
    if bench_boost:
        # Prefer the strongest XI among equally scoring full squads and transfer counts.
        lineup_objective = np.zeros(hit + 1)
        lineup_objective[n:2 * n] = [-row[0] if row[0] is not None else 0 for row in points]
        lineup_tie = milp(
            lineup_objective, integrality=np.ones(hit + 1), bounds=Bounds(0, upper),
            constraints=[
                LinearConstraint(matrix, lower_limits, upper_limits),
                LinearConstraint(objective, -np.inf, result.fun + 1e-8),
                LinearConstraint(transfer_objective, -np.inf, round(tied.fun)),
            ],
            options={"mip_rel_gap": 0.0},
        )
        if not lineup_tie.success:
            raise ValueError(f"Could not resolve Bench Boost lineup: {lineup_tie.message}")
        tied = lineup_tie
    selected = tied.x > 0.5
    incoming = tuple(i for i in new if selected[i])
    outgoing = tuple(i for i in owned if not selected[i])
    next_state = SquadState(
        tuple((ids[i], paid.get(ids[i], market[i])) for i in range(n) if selected[i]),
        state.bank_tenths + sum(sale[i] for i in outgoing) - sum(market[i] for i in incoming),
        min(free_transfer_cap, max(0, state.free_transfers - len(incoming)) + 1),
    )
    lineups = tuple(
        tuple(ids[i] for i in range(n) if selected[n * (week + 1) + i])
        for week in range(horizon)
    )
    hit_points = max(0, len(incoming) - state.free_transfers) * hit_cost
    return TransferDecision(
        tuple(ids[i] for i in incoming), tuple(ids[i] for i in outgoing),
        next_state, hit_points,
        lineups, float(-objective[:hit] @ selected[:hit] - hit_points),
    )
