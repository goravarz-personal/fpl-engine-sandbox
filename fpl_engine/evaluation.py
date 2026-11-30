"""Compare horizon policies on a common, chronological evaluation window."""

from dataclasses import dataclass
from datetime import datetime

from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import Fixture, HORIZONS, Observation, Player, before_deadline, forecast
from fpl_engine.planning import plan_sequence
from fpl_engine.scoring import Outcome, Score, settle
from fpl_engine.transfers import SquadState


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
) -> dict[int, tuple[EvaluationScore, ...]]:
    """Replan each policy at each deadline and settle the first XI.

    The caller must verify source provenance before supplying captures.
    With appearance labels, settle ordered autosubs and captaincy. The same
    initial squad, deadlines, scoring labels and rules apply to all horizons.
    """
    if not rounds:
        raise ValueError("At least one common evaluation round is required")
    snapshots = [round_.snapshot for round_ in rounds]
    for first, second in zip(snapshots, snapshots[1:]):
        if second.week != first.week + 1 or not before_deadline(first.deadline, second.deadline):
            raise ValueError("Rounds must be consecutive and in chronological order")

    if len({round_.appearances is not None for round_ in rounds}) != 1:
        raise ValueError("Use the same scoring mode for all evaluation rounds")

    horizons = (1, *HORIZONS)
    states = dict.fromkeys(horizons, initial)
    scores = {horizon: [] for horizon in horizons}
    for round_ in rounds:
        capture = round_.snapshot
        forecasts = forecast(
            start_week=capture.week, deadline=capture.deadline,
            players_captured_at=capture.players_captured_at,
            fixtures_captured_at=capture.fixtures_captured_at,
            players=capture.players, fixtures=capture.fixtures,
            covered_weeks=capture.covered_weeks, history=capture.history, final_week=capture.final_week,
        )
        decisions = {
            horizon: plan_sequence(
                forecasts, states[horizon], min(horizon, capture.final_week - capture.week + 1),
                beam_width=beam_width,
                free_transfer_cap=free_transfer_cap, hit_cost=hit_cost,
            ).weeks[0]
            for horizon in horizons
        }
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
            official = None
            if full_scoring:
                outcomes = {player: Outcome(positions[player], round_.final_points[player],
                                            player in round_.appearances) for player in needed}
                official = settle(lineup, bench, captain, vice, outcomes, hit_points=decision.hit_points)
            scores[horizon].append(EvaluationScore(
                capture.week, lineup, len(decision.incoming),
                sum(round_.final_points[player] for player in lineup), decision.hit_points, official,
            ))
            states[horizon] = decision.state
    return {horizon: tuple(results) for horizon, results in scores.items()}
