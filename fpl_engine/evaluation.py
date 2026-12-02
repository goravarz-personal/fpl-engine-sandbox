"""Compare horizon policies on a common, chronological evaluation window."""

from dataclasses import dataclass
from datetime import datetime

from fpl_engine.captaincy import select_captains
from fpl_engine.chips import Chip, ChipRules, ChipState, SeasonRules
from fpl_engine.forecast import Fixture, HORIZONS, Observation, Player, before_deadline, forecast
from fpl_engine.planning import plan_chips, plan_sequence
from fpl_engine.scoring import Outcome, Score, settle
from fpl_engine.transfers import SquadState, optimize


@dataclass(frozen=True)
class DeadlineSnapshot:
    week: int
    deadline: datetime
    players_captured_at: datetime
    fixtures_captured_at: datetime
    players: tuple[Player, ...]
    fixtures: tuple[Fixture, ...]
    covered_weeks: frozenset[int]
    history: tuple[Observation, ...]
    final_week: int = 38
    season: str | None = None


@dataclass(frozen=True)
class EvaluationRound:
    snapshot: DeadlineSnapshot
    final_points: dict[int, int]
    appearances: frozenset[int] | None = None


@dataclass(frozen=True)
class EvaluationScore:
    week: int
    lineup: tuple[int, ...]
    transfers: int
    realized_xi_points: int
    hits: int
    official_score: Score | None = None
    chip: Chip | None = None

    @property
    def net_points(self) -> int:
        return self.official_score.points if self.official_score is not None else self.net_xi_points

    @property
    def net_xi_points(self) -> int:
        return self.realized_xi_points - self.hits


def compare_horizons(
    rounds: tuple[EvaluationRound, ...],
    initial: SquadState,
    *,
    beam_width: int = 4,
    free_transfer_cap: int = 5,
    hit_cost: int = 4,
    chip_rules: ChipRules | None = None,
    chip_lookahead: int = max(HORIZONS),
    season_rules: SeasonRules | None = None,
    include_hold_baseline: bool = False,
) -> dict[int | str, tuple[EvaluationScore, ...]]:
    """Replan each policy at each deadline and settle the first XI.

    The caller must verify source provenance before supplying captures.
    With appearance labels, settle ordered autosubs and captaincy. The same
    initial squad, deadlines, scoring labels and rules apply to all horizons.
    The optional hold baseline reselects the XI without transfers or chips.
    """
    if not rounds:
        raise ValueError("At least one common evaluation round is required")
    snapshots = [round_.snapshot for round_ in rounds]
    if season_rules is not None:
        if chip_rules is not None:
            raise ValueError("Supply a season profile or standalone chip rules")
        if any(s.season != season_rules.season or s.final_week != season_rules.final_week
               for s in snapshots):
            raise ValueError("Snapshot season does not match the rules profile")
        chip_rules = season_rules.chips
        free_transfer_cap = season_rules.free_transfer_cap
        hit_cost = season_rules.hit_cost
    for first, second in zip(snapshots, snapshots[1:]):
        if second.week != first.week + 1 or not before_deadline(first.deadline, second.deadline):
            raise ValueError("Rounds must be consecutive and in chronological order")

    if len({round_.appearances is not None for round_ in rounds}) != 1:
        raise ValueError("Use the same scoring mode for all evaluation rounds")

    if chip_rules is not None and chip_lookahead < 1:
        raise ValueError("Chip lookahead must include the current week")
    if chip_rules is not None and rounds[0].appearances is None:
        raise ValueError("Chip evaluation requires finalized appearance labels")

    horizons = (1, *HORIZONS)
    policies = (*horizons, "hold") if include_hold_baseline else horizons
    states = dict.fromkeys(policies, initial)
    ledgers = dict.fromkeys(horizons, ChipState())
    scores = {policy: [] for policy in policies}
    for round_ in rounds:
        capture = round_.snapshot
        forecasts = forecast(
            start_week=capture.week, deadline=capture.deadline,
            players_captured_at=capture.players_captured_at,
            fixtures_captured_at=capture.fixtures_captured_at,
            players=capture.players, fixtures=capture.fixtures,
            covered_weeks=capture.covered_weeks, history=capture.history, final_week=capture.final_week,
            forecast_weeks=max(max(HORIZONS), chip_lookahead) if chip_rules else max(HORIZONS),
        )
        decisions, chosen_chips = {}, {}
        for horizon in horizons:
            length = min(horizon, capture.final_week - capture.week + 1)
            settings = {"beam_width": beam_width, "free_transfer_cap": free_transfer_cap,
                        "hit_cost": hit_cost}
            if chip_rules is None:
                decisions[horizon] = plan_sequence(forecasts, states[horizon], length, **settings).weeks[0]
            else:
                chosen = plan_chips(
                    forecasts, states[horizon], capture.week, length, rules=chip_rules,
                    inventory=ledgers[horizon],
                    allocation_weeks=min(chip_lookahead, capture.final_week - capture.week + 1),
                    **settings,
                ).first
                decisions[horizon] = chosen.transfer
                if chosen.chip is not None:
                    chosen_chips[horizon] = chosen

        if include_hold_baseline:
            decisions["hold"] = optimize(
                forecasts, states["hold"], 1, free_transfer_cap=free_transfer_cap,
                hit_cost=hit_cost, max_transfers=0,
            )

        projected = {entry.player.player_id: entry.weekly_points[0] for entry in forecasts}
        positions = {entry.player.player_id: entry.player.position for entry in forecasts}

        def rank(player):
            prediction = projected[player]
            return (prediction is None, -prediction if prediction is not None else 0, player)

        selections = {}
        for horizon, decision in decisions.items():
            lineup = decision.weekly_lineups[0]
            squad = set(dict(decision.state.purchase_prices))
            bench = tuple(sorted(squad.difference(lineup), key=rank))
            captain, vice = select_captains(lineup, forecasts, capture)
            selections[horizon] = lineup, bench, captain, vice

        for horizon, decision in decisions.items():
            lineup, bench, captain, vice = selections[horizon]
            full_scoring = round_.appearances is not None
            needed = lineup + bench if full_scoring else lineup
            if not set(needed) <= round_.final_points.keys():
                raise ValueError(f"Missing realized outcomes for week {capture.week}")
            chosen = chosen_chips.get(horizon)
            chip = chosen.chip if chosen is not None else None
            official = None
            if full_scoring:
                outcomes = {player: Outcome(positions[player], round_.final_points[player],
                                            player in round_.appearances) for player in needed}
                official = settle(
                    lineup, bench, captain, vice, outcomes, hit_points=decision.hit_points,
                    bench_boost=chip == Chip.BENCH_BOOST,
                    triple_captain=chip == Chip.TRIPLE_CAPTAIN,
                )
            scores[horizon].append(EvaluationScore(
                capture.week, lineup, len(decision.incoming),
                sum(round_.final_points[player] for player in lineup), decision.hit_points, official, chip,
            ))
            states[horizon] = chosen.carried if chosen is not None else decision.state
            if chosen is not None:
                ledgers[horizon] = chosen.inventory
    return {horizon: tuple(results) for horizon, results in scores.items()}
