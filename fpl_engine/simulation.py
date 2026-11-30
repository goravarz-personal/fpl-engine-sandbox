"""Seeded empirical player-gameweek scenarios."""

from random import Random

from fpl_engine.forecast import before_deadline
from fpl_engine.scoring import Outcome


def simulate_gameweek(snapshot, *, draws: int, seed: int):
    """Sample prior fixture outcomes per player, with a position-level fallback.

    The initial model samples independently across players and fixtures. It
    retains within-player dependence between each appearance and its points.
    Missing prior samples for players with fixtures are an error.
    """
    if draws < 1:
        raise ValueError("At least one simulation draw is required")
    if not (
        before_deadline(snapshot.players_captured_at, snapshot.deadline)
        and before_deadline(snapshot.fixtures_captured_at, snapshot.deadline)
        and snapshot.week in snapshot.covered_weeks
    ):
        raise ValueError("Simulation requires a predeadline player and fixture capture")
    individual, position, seen = {}, {}, set()
    for row in snapshot.history:
        if (
            row.week >= snapshot.week or row.appeared is None
            or not before_deadline(row.available_at, snapshot.deadline)
        ):
            continue
        key = (row.player_id, row.fixture_id)
        if key in seen:
            raise ValueError("Duplicate historical player-fixture observation")
        seen.add(key)
        observation = (row.points, row.appeared)
        individual.setdefault(row.player_id, []).append(observation)
        position.setdefault(row.position, []).append(observation)

    club_counts = {}
    fixtures = set()
    for match in snapshot.fixtures:
        if match.fixture_id in fixtures or match.home == match.away:
            raise ValueError("Duplicate fixture or repeated club")
        fixtures.add(match.fixture_id)
        if match.week == snapshot.week:
            for club in (match.home, match.away):
                club_counts[club] = club_counts.get(club, 0) + 1

    pools = {}
    for player in snapshot.players:
        sample = individual.get(player.player_id) or position.get(player.position)
        count = club_counts.get(player.club, 0)
        if count and not sample:
            raise ValueError(f"No prior appearance sample for player {player.player_id}")
        if player.player_id in pools:
            raise ValueError("Duplicate eligible player")
        pools[player.player_id] = (player.position, count, sample)

    rng = Random(seed)
    scenarios = []
    for _ in range(draws):
        outcomes = {}
        for player, (role, count, sample) in sorted(pools.items()):
            selected = [rng.choice(sample) for _ in range(count)]
            outcomes[player] = Outcome(
                role, sum(points for points, _ in selected), any(played for _, played in selected)
            )
        scenarios.append((1 / draws, outcomes))
    return tuple(scenarios)


def score_policy_draws(snapshot, recommendation: dict, *, draws: int, seed: int) -> dict:
    """Score an already chosen XI under shared-seed empirical scenarios."""
    from statistics import mean

    from fpl_engine.scoring import settle

    if recommendation["week"] != snapshot.week or (
        snapshot.season is not None and recommendation["season"] != snapshot.season
    ):
        raise ValueError("Simulation and recommendation gameweeks must match")
    chip = recommendation.get("chip")
    values = sorted(settle(
        tuple(recommendation["starters"]), tuple(recommendation["bench"]),
        recommendation["captain"], recommendation["vice"], outcomes,
        hit_points=recommendation["hit_points"], bench_boost=chip == "bench_boost",
        triple_captain=chip == "triple_captain",
    ).points for _, outcomes in simulate_gameweek(snapshot, draws=draws, seed=seed))
    return {
        "draws": draws, "seed": seed, "mean_net_points": mean(values),
        "p10": values[(draws - 1) // 10],
        "p50": values[(draws - 1) // 2],
        "p90": values[9 * (draws - 1) // 10],
    }
