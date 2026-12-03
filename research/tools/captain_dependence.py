"""Captain fallback bounds with empirical marginals and unspecified dependence."""
from collections import defaultdict
from itertools import permutations
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14


def fallback_bounds(miss, vice_points):
    """Assign captain absence to worst/best ranks of the vice scoring marginal."""
    if not 0 <= miss <= 1 or not vice_points or not all(isfinite(x) for x in vice_points):
        raise ValueError("Need a finite vice distribution and valid no-show probability")
    ranks = sorted(vice_points)
    width = 1 / len(ranks)

    def accumulate(order):
        return sum(score * min(width, max(0, miss - idx * width))
                   for idx, score in enumerate(order))

    return accumulate(ranks), accumulate(reversed(ranks))


def pair_view(history, captain, vice):
    current, reserve = history[captain], history[vice]
    miss = sum(not played for _, played in current) / len(current)
    captain_points = mean(points for points, _ in current)
    # Official scoring only credits the vice if they appeared, even on a negative score.
    vice_points = [points if played else 0 for points, played in reserve]
    low, high = fallback_bounds(miss, vice_points)
    return {"captain": captain, "vice": vice, "captain_observations": len(current),
            "vice_observations": len(reserve), "empirical_captain_mean": captain_points,
            "empirical_captain_nonappearance": miss,
            "empirical_captain_7_plus": sum(points >= 7 for points, _ in current) / len(current),
            "independence_captain_bonus": captain_points + miss * mean(vice_points),
            "conditional_empirical_bonus_bounds": [captain_points + low, captain_points + high]}


def run(source, digest):
    snapshot, captures = read_input_archive(source, digest)
    squad = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    squad["current_gameweek"] = snapshot.week
    profile = json.loads(Path("configs/official-2026-27.json").read_bytes())
    advice = advise(snapshot, captures, squad, profile)
    choice = advice["alternatives"][advice["recommendation"]]
    xi = set(choice["xi"])
    club_fixtures = defaultdict(int)
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            for club in (fixture.home, fixture.away):
                club_fixtures[club] += 1
    people = {p.player_id: p for p in snapshot.players}
    # A gameweek marginal from fixture samples is only defensible here for singles.
    history = defaultdict(list)
    for row in snapshot.history:
        if (row.player_id in xi and club_fixtures[people[row.player_id].club] == 1
                and row.appeared is not None and snapshot.week - 5 <= row.week < snapshot.week
                and before_deadline(row.available_at, snapshot.deadline)):
            history[row.player_id].append((row.points, row.appeared))
    stable_pair = choice["captain"], choice["vice"]
    if not all(history.get(player) for player in stable_pair):
        return {"week": snapshot.week, "status": "missing_single_fixture_marginals"}
    choices = [pair_view(history, a, b) for a, b in permutations(sorted(history), 2)]
    best = max(choices, key=lambda row: row["conditional_empirical_bonus_bounds"][0])
    return {"week": snapshot.week, "players_with_marginals": len(history), "pairs": len(choices),
            "stable": pair_view(history, *stable_pair), "best_empirical_lower_bound": best}


if __name__ == "__main__":
    print(json.dumps({"classification": "Prior empirical marginals only, no calibrated outcomes or promotion",
                      "origins": [run(GW13, SHA13), run(GW14, SHA14)]}, indent=2))
