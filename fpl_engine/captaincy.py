"""Select captain and vice using points and estimated nonappearance risk."""

from itertools import permutations

from fpl_engine.forecast import Forecast, before_deadline


def select_captains(lineup, forecasts: tuple[Forecast, ...], snapshot):
    """Estimate a no-show from prior appearance labels and scheduled fixtures.

    The baseline assumes independent fixture appearances and independent
    captain/vice outcomes. Missing appearance history contributes no fallback
    credit. Predicted points already include appearance risk.
    """
    history = {}
    for row in snapshot.history:
        if (row.week < snapshot.week and row.appeared is not None
                and before_deadline(row.available_at, snapshot.deadline)):
            history.setdefault(row.player_id, []).append(row.appeared)

    matches = {}
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            for club in (fixture.home, fixture.away):
                matches[club] = matches.get(club, 0) + 1

    expected, risk = {}, {}
    for entry in forecasts:
        player = entry.player
        if player.player_id not in lineup:
            continue
        expected[player.player_id] = entry.weekly_points[0]
        observations = history.get(player.player_id, ())
        count = matches.get(player.club, 0)
        miss = 1 - sum(observations) / len(observations) if observations else 0
        risk[player.player_id] = miss ** count

    def value(pair):
        captain, vice = pair
        return expected[captain] + risk[captain] * expected[vice]

    return max(permutations(sorted(lineup), 2), key=value)
