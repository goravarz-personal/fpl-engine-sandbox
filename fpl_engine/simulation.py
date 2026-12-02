"""Seeded empirical player-gameweek scenarios."""

from random import Random

from fpl_engine.forecast import before_deadline
from fpl_engine.scoring import Outcome


def simulate_gameweek(snapshot, *, draws: int, seed: int, shared_club_rank: float = 0.0):
    """Sample prior fixture outcomes per player, with a position-level fallback.

    The default samples independently. In a fraction of club-fixture draws,
    the sensitivity model shares the same empirical rank across teammates.
    Each player's marginal appearance and points distribution is retained.
    The shared fraction requires calibration before predictive use.
    """
    if not 0 <= shared_club_rank <= 1:
        raise ValueError("Shared club-rank probability must be between zero and one")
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

    club_fixtures = {}
    fixtures = set()
    for match in snapshot.fixtures:
        if match.fixture_id in fixtures or match.home == match.away:
            raise ValueError("Duplicate fixture or repeated club")
        fixtures.add(match.fixture_id)
        if match.week == snapshot.week:
            for club in (match.home, match.away):
                club_fixtures.setdefault(club, []).append(match.fixture_id)

    pools = {}
    for player in snapshot.players:
        sample = individual.get(player.player_id) or position.get(player.position)
        keys = tuple((player.club, fixture) for fixture in club_fixtures.get(player.club, ()))
        if keys and not sample:
            raise ValueError(f"No prior appearance sample for player {player.player_id}")
        if player.player_id in pools:
            raise ValueError("Duplicate eligible player")
        ranked = sorted(sample) if shared_club_rank and keys else sample
        pools[player.player_id] = (player.position, keys, ranked)

    rng = Random(seed)
    scenarios = []
    for _ in range(draws):
        outcomes = {}
        ranks = {}
        if shared_club_rank:
            for club, matches in sorted(club_fixtures.items()):
                for fixture in sorted(matches):
                    if rng.random() < shared_club_rank:
                        ranks[club, fixture] = rng.random()
        for player, (role, keys, sample) in sorted(pools.items()):
            selected = [sample[int(ranks[key] * len(sample))] if key in ranks else rng.choice(sample)
                        for key in keys]
            outcomes[player] = Outcome(
                role, sum(points for points, _ in selected), any(played for _, played in selected)
            )
        scenarios.append((1 / draws, outcomes))
    return tuple(scenarios)


def score_policy_draws(snapshot, recommendation: dict, *, draws: int, seed: int,
                       shared_club_rank: float = 0.0) -> dict:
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
    ).points for _, outcomes in simulate_gameweek(
        snapshot, draws=draws, seed=seed, shared_club_rank=shared_club_rank
    ))
    return {
        "draws": draws, "seed": seed, "mean_net_points": mean(values),
        "p10": values[(draws - 1) // 10],
        "p50": values[(draws - 1) // 2],
        "p90": values[9 * (draws - 1) // 10],
    }


def compare_point_distributions(candidate, benchmark, actual):
    """Score paired empirical draws on the same observed player vector."""
    import numpy as np
    from scipy.spatial.distance import pdist

    actual = np.asarray(actual, dtype=float)
    if actual.ndim != 1 or not actual.size or not np.isfinite(actual).all():
        raise ValueError("Distribution scoring requires a finite observed player vector")

    def score(draws):
        draws = np.asarray(draws, dtype=float)
        if (draws.ndim != 2 or not len(draws) or draws.shape[1] != len(actual)
                or not np.isfinite(draws).all()):
            raise ValueError("Draws must share the finite observed player dimensions")
        count = len(draws)
        ordered = np.sort(draws, axis=0)
        weights = (2 * np.arange(count) + 1 - count) / count ** 2
        crps = np.abs(draws - actual).mean(axis=0) - weights @ ordered
        energy = np.linalg.norm(draws - actual, axis=1).mean() - pdist(draws).sum() / count ** 2
        return {"draws": count, "mean_crps": float(crps.mean()), "energy_score": float(energy)}

    first, second = score(candidate), score(benchmark)
    return {"players": len(actual), "candidate": first, "benchmark": second,
            "delta_mean_crps": first["mean_crps"] - second["mean_crps"],
            "delta_energy_score": first["energy_score"] - second["energy_score"]}
