"""Receipt-gated historical inputs for the research-only attacking channel."""

from collections import defaultdict
from datetime import datetime
from math import isfinite
from statistics import mean

from fpl_engine.forecast import before_deadline
from research.tools.tactical_channel import fit_channel


def possession_profile(matches, fixture, club, cutoff):
    if club not in (fixture.home, fixture.away):
        raise ValueError("Club is absent from the requested fixture")
    history = defaultdict(list)
    by_venue = defaultdict(list)
    for match, available, home, away in matches:
        if match.fixture_id == fixture.fixture_id or not before_deadline(available, cutoff):
            continue
        for venue, team, value in ((True, match.home, home), (False, match.away, away)):
            history[team, venue].append(value)
            by_venue[venue].append(value)
    at_home = club == fixture.home
    opponent = fixture.away if at_home else fixture.home
    own, opposing = history[club, at_home], history[opponent, not at_home]
    if min(len(own), len(opposing)) < 2:
        return None
    own_rate = (sum(own) + 4 * mean(by_venue[at_home])) / (len(own) + 4)
    opponent_rate = (sum(opposing) + 4 * mean(by_venue[not at_home])) / (len(opposing) + 4)
    return (own_rate + 100 - opponent_rate) / 2


def admit_rows(snapshot, fixtures, receipts, member):
    """Use caller-trusted source receipts and reconcile exact fixture identities."""
    rows, seen = [], set()
    for body, evidence in receipts:
        payload = evidence.read(body, snapshot.deadline)
        if payload["season"] != snapshot.season:
            raise ValueError("Source season differs from forecast season")
        for row in payload[member]:
            fixture = fixtures.get(row["fixture_id"])
            kickoff = datetime.fromisoformat(row["kickoff_at"])
            key = (row["fixture_id"], row.get("player_id")) if member == "components" else row["fixture_id"]
            if (key in seen or fixture is None or fixture.finished is not True
                    or fixture.week >= snapshot.week or fixture.kickoff_at != kickoff
                    or (fixture.home, fixture.away) != (row["home"], row["away"])
                    or row["checked"] is not True
                    or not before_deadline(kickoff, evidence.captured_at)):
                raise ValueError("Unreconciled or non-prior checked fixture evidence")
            seen.add(key)
            rows.append((fixture, evidence.available_at, row))
    return sorted(rows, key=lambda item: (item[0].kickoff_at, item[0].fixture_id,
                                          item[2].get("player_id", 0)))


def fit_origin(snapshot, possession_receipts, component_receipts, historical_deadlines_receipt):
    """Build position coefficients and per-fixture profiles at one fixed origin.

    Components are truth labels from a trusted checked player-fixture adapter
    with effective club and position. No current membership is backfilled.
    """
    fixtures = {fixture.fixture_id: fixture for fixture in snapshot.fixtures}
    if len(fixtures) != len(snapshot.fixtures):
        raise ValueError("Ambiguous calendar fixture ID")
    matches = []
    for fixture, available, row in admit_rows(snapshot, fixtures, possession_receipts, "possession"):
        values = row.get("home_possession"), row.get("away_possession")
        if any(value is not None and (type(value) not in (int, float)
                or not isfinite(value) or not 0 <= value <= 100) for value in values):
            raise ValueError("Invalid possession percentage")
        if all(value is not None for value in values):
            matches.append((fixture, available, *values))
    components = admit_rows(snapshot, fixtures, component_receipts, "components")
    cutoffs = {}
    if historical_deadlines_receipt is not None:
        body, evidence = historical_deadlines_receipt
        release = evidence.read(body, snapshot.deadline)
        if release["season"] != snapshot.season:
            raise ValueError("Historical deadline season mismatch")
        cutoffs = {int(week): datetime.fromisoformat(stamp)
                   for week, stamp in release["deadlines"].items()}
        if any(week < 1 or week >= snapshot.week or not before_deadline(stamp, snapshot.deadline)
               for week, stamp in cutoffs.items()):
            raise ValueError("Invalid historical deadline")
    histories, samples = defaultdict(list), defaultdict(list)
    for fixture, available, row in components:
        player, club, position = row["player_id"], row["club"], row["position"]
        observed = row["attacking_points"]
        if (club not in (fixture.home, fixture.away) or position not in ("GK", "DEF", "MID", "FWD")
                or type(player) is not int or player <= 0 or type(observed) is not int or observed < 0):
            raise ValueError("Invalid historical player component identity or score")
        cutoff = cutoffs.get(fixture.week)
        previous = histories[player]
        if cutoff is not None:
            if not before_deadline(cutoff, fixture.kickoff_at):
                raise ValueError("Historical deadline must precede kickoff")
            lag = [value for received, value in previous if before_deadline(received, cutoff)][-5:]
            profile = possession_profile(matches, fixture, club, cutoff)
            if lag and profile is not None and position != "GK":
                samples[position].append((profile, observed - mean(lag)))
        previous.append((available, observed))
    fits = {position: fit for position, rows in sorted(samples.items()) if (fit := fit_channel(rows))}
    current = {fixture.fixture_id: {club: possession_profile(matches, fixture, club, snapshot.deadline)
                                    for club in (fixture.home, fixture.away)}
               for fixture in sorted(snapshot.fixtures, key=lambda f: f.fixture_id)
               if fixture.week == snapshot.week and fixture.kickoff_at is not None
               and before_deadline(snapshot.deadline, fixture.kickoff_at)}
    return fits, current, {position: len(rows) for position, rows in sorted(samples.items())}


def adjusted_points(player, fixture_id, baseline, attacking_component, fits, profiles):
    """Preserve the champion total wherever the channel cannot be estimated."""
    fit = fits.get(player.position)
    profile = profiles.get(fixture_id, {}).get(player.club)
    if fit is None or profile is None or attacking_component is None:
        return baseline
    return baseline + fit.adjust(attacking_component, profile) - attacking_component
