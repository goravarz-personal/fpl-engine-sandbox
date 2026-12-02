"""Settle an FPL gameweek from finalized player outcomes."""

from dataclasses import dataclass
from itertools import combinations

from fpl_engine.transfers import SQUAD_COUNTS, XI_MAXIMUM, XI_MINIMUM


@dataclass(frozen=True)
class Outcome:
    position: str
    points: int
    appeared: bool


@dataclass(frozen=True)
class Score:
    points: int
    lineup: tuple[int, ...]
    substitutions: tuple[tuple[int, int], ...]
    bonus_player: int | None
    captain_bonus: int


def legal_formation(lineup: tuple[int, ...], outcomes: dict[int, Outcome]) -> bool:
    positions = [outcomes[player].position for player in lineup]
    return all(
        XI_MINIMUM[position] <= positions.count(position) <= XI_MAXIMUM[position]
        for position in SQUAD_COUNTS
    )


def settle(
    starters: tuple[int, ...],
    bench: tuple[int, ...],
    captain: int,
    vice: int,
    outcomes: dict[int, Outcome],
    *,
    bench_boost: bool = False,
    triple_captain: bool = False,
    hit_points: int = 0,
) -> Score:
    """Settle the XI, ordered bench and captain from gameweek-wide appearances.

    Outcomes aggregate across all fixtures in the gameweek. The caller must
    provide finalized appearance flags, including cards that count as play.
    The bench contains one goalkeeper and three outfield players in priority
    order. Bench boost and triple captain are mutually exclusive.
    """
    squad = starters + bench
    if (
        len(starters) != 11 or len(bench) != 4 or len(set(squad)) != 15
        or captain == vice or not {captain, vice} <= set(starters)
        or bench_boost and triple_captain or hit_points < 0
        or not set(squad) <= outcomes.keys()
    ):
        raise ValueError("Invalid lineup, captain, chip, hit, or incomplete outcomes")
    if any(
        sum(outcomes[player].position == position for player in squad) != count
        for position, count in SQUAD_COUNTS.items()
    ) or not legal_formation(starters, outcomes):
        raise ValueError("Invalid squad positions or starting formation")

    lineup = starters
    changes = ()
    if not bench_boost:
        changes = autosubs(starters, bench, outcomes)
        replacements = dict(changes)
        lineup = tuple(replacements.get(player, player) for player in starters)

    bonus = next((player for player in (captain, vice) if outcomes[player].appeared), None)
    multiplier = 2 if triple_captain else 1
    bonus_points = multiplier * outcomes[bonus].points if bonus is not None else 0
    scoring_players = squad if bench_boost else lineup
    total = sum(outcomes[player].points for player in scoring_players) + bonus_points - hit_points
    return Score(total, lineup, changes, bonus, bonus_points)


def autosubs(starters, bench, outcomes):
    keeper = next(p for p in starters if outcomes[p].position == "GK")
    backup = next(p for p in bench if outcomes[p].position == "GK")
    keeper_changes = ()
    if not outcomes[keeper].appeared and outcomes[backup].appeared:
        keeper_changes = ((keeper, backup),)
    absent = tuple(
        p for p in starters if outcomes[p].position != "GK" and not outcomes[p].appeared
    )
    available = tuple(
        p for p in bench if outcomes[p].position != "GK" and outcomes[p].appeared
    )
    for count in range(min(len(absent), len(available)), 0, -1):
        for incoming in combinations(available, count):
            for outgoing in combinations(absent, count):
                updated = tuple(p for p in starters if p not in outgoing) + incoming
                if legal_formation(updated, outcomes):
                    return keeper_changes + tuple(zip(outgoing, incoming))
    return keeper_changes


def choose_captains(
    starters: tuple[int, ...],
    scenarios: tuple[tuple[float, dict[int, Outcome]], ...],
) -> tuple[int, int]:
    """Maximize expected captain bonus using weighted, joint forecast scenarios."""
    from itertools import permutations
    from math import isfinite

    if len(set(starters)) != 11 or len(starters) != 11 or not scenarios:
        raise ValueError("Provide a unique starting XI and at least one scenario")
    if any(
        not isfinite(weight) or weight <= 0 or not set(starters) <= outcomes.keys()
        for weight, outcomes in scenarios
    ):
        raise ValueError("Scenario weights must be positive and XI outcomes complete")

    def value(pair):
        captain, vice = pair
        return sum(
            weight * (
                outcomes[captain].points if outcomes[captain].appeared
                else outcomes[vice].points if outcomes[vice].appeared else 0
            )
            for weight, outcomes in scenarios
        )

    return max(permutations(starters, 2), key=value)
