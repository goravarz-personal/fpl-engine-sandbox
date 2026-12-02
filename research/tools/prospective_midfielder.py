"""Offline preparation for the separately predeclared midfielder ownership pair."""
from dataclasses import replace

from fpl_engine.forecast import Forecast
from fpl_engine.input_archive import read_input_archive
from fpl_engine.transfers import draft_squad, optimize


POLICIES = ("recent_five", "midfield_opponent")


def admitted_origin(path, digest, *, season, week, reserved_weeks, opening_week, previous_week=None):
    """Load common prices and calendar only after the three reserved origins."""
    if (len(reserved_weeks) != 3 or sorted(set(reserved_weeks)) != list(reserved_weeks)
            or reserved_weeks[0] != 15 or opening_week <= reserved_weeks[-1]):
        raise ValueError("Earlier guarded trials must have distinct reserved origins")
    if not opening_week <= week < opening_week + 4 or previous_week != (
        None if week == opening_week else week - 1
    ):
        raise ValueError("The four-origin block cannot skip a matched opening or predecessor")
    snapshot, captures = read_input_archive(path, digest)
    if (snapshot.season, snapshot.week) != (season, week):
        raise ValueError("Official receipt belongs to another origin")
    if week not in snapshot.covered_weeks or not {"raw_bootstrap", "raw_fixtures"} <= captures.keys():
        raise ValueError("Both official predeadline prices and fixtures are required")
    return snapshot


def pair_projections(snapshot, estimates, ratios):
    """Apply the fixed modifier only to midfielders with exactly one fixture."""
    if any(not .85 <= ratio <= 1.15 for ratio in ratios.values()):
        raise ValueError("Opponent modifier lies outside the declared bounds")
    current = {player.player_id: player for player in snapshot.players}
    if (len(estimates) != len(current) or {row.player.player_id for row in estimates} != current.keys()
            or any(current[row.player.player_id] != row.player or len(row.weekly_points) != 1
                   for row in estimates)):
        raise ValueError("Both policies must use the same captured immediate player pool")
    opponents = {}
    for fixture in snapshot.fixtures:
        if fixture.week == snapshot.week:
            opponents.setdefault(fixture.home, []).append((fixture.away, True))
            opponents.setdefault(fixture.away, []).append((fixture.home, False))
    result = []
    for entry in estimates:
        club = opponents.get(entry.player.club, ())
        points, = entry.weekly_points
        if entry.player.position == "MID" and len(club) == 1 and points is not None:
            entry = Forecast(entry.player, (points * ratios.get(club[0], 1.0),))
        result.append(entry)
    return dict(zip(POLICIES, (tuple(estimates), tuple(result))))


def plan_pair(projections, *, free_transfer_cap, previous=None):
    """Use shared initial ownership, then independently carry each free-only path."""
    if previous is None:
        opening = draft_squad(projections["recent_five"], 1000)
        states = dict.fromkeys(POLICIES, replace(opening, free_transfers=1))
    else:
        if set(previous) != set(POLICIES):
            raise ValueError("Both previous ownership paths are required")
        states = previous
    return {
        name: optimize(projections[name], states[name], 1, free_transfer_cap=free_transfer_cap,
                       max_transfers=states[name].free_transfers)
        for name in POLICIES
    }
