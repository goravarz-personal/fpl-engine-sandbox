"""Apply public, point-in-time availability to operational selection."""

from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime
import re
from zoneinfo import ZoneInfo

from fpl_engine.forecast import before_deadline

LONDON = ZoneInfo("Europe/London")
MONTHS = {name: index for index, name in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1
)}
RETURN = re.compile(r"(?:Suspended until|Expected back) (\d{1,2}) ([A-Za-z]{3})$")


def reported_return(row, captured_at):
    """Accept only dated official return text already present at capture."""
    news_added = row.get("news_added")
    match = RETURN.search(row.get("news") or "")
    if not match or not news_added or row.get("status") not in {"s", "i"}:
        return None
    published = datetime.fromisoformat(news_added)
    if published.utcoffset() is None or published > captured_at:
        return None
    local_date = published.astimezone(LONDON).date()
    month = MONTHS.get(match[2].title())
    if month is None:
        return None
    try:
        year = local_date.year + int(month < local_date.month)
        result = date(year, month, int(match[1]))
    except ValueError:
        return None
    return result if result >= local_date else None


def operational_availability(forecasts, snapshot, bootstrap, captured_at, club_games):
    """Keep ownership separate from eligibility for each projected Gameweek.

    A confirmed next-round absence masks the whole round unless a dated
    suspension ends between its fixtures. A future injury return is an
    estimate. Partial rounds prorate the existing aggregate points.
    """
    if not before_deadline(captured_at, snapshot.deadline):
        raise ValueError("Availability must precede the deadline")
    official = {row["id"]: row for row in bootstrap["elements"]}
    calendar = defaultdict(list)
    for fixture in snapshot.fixtures:
        if fixture.week >= snapshot.week:
            for club in (fixture.home, fixture.away):
                calendar[club, fixture.week].append(fixture)
    for fixtures in calendar.values():
        fixtures.sort(key=lambda f: (f.kickoff_at is None, f.kickoff_at or snapshot.deadline, f.fixture_id))

    unavailable, returns, adjusted = set(), {}, []
    for entry in forecasts:
        player = entry.player
        row = official[player.player_id]
        status = row.get("status")
        absent = row.get("chance_of_playing_next_round") == 0 or status in {"s", "u", "n"}
        expected_return = reported_return(row, captured_at)
        if expected_return is not None:
            returns[player.player_id] = expected_return.isoformat()
        points, elapsed = [], 0
        for offset, projected in enumerate(entry.weekly_points):
            fixtures = calendar[player.club, snapshot.week + offset]
            relevant = fixtures if offset == 0 else fixtures[:max(0, club_games - elapsed)]
            elapsed += len(fixtures)
            blocked = 0
            for index, fixture in enumerate(relevant):
                kickoff = fixture.kickoff_at.astimezone(LONDON).date() if fixture.kickoff_at else None
                before_return = expected_return is not None and (kickoff is None or kickoff < expected_return)
                suspension_ends = status == "s" and expected_return is not None and not before_return
                if (before_return or
                        (offset == 0 and absent and (index == 0 or not suspension_ends))):
                    blocked += 1
            if offset == 0 and absent and not fixtures:
                unavailable.add(player.player_id)
                projected = None
            elif blocked and blocked == len(relevant):
                if offset == 0:
                    unavailable.add(player.player_id)
                projected = None
            elif blocked and projected is not None:
                projected *= (len(relevant) - blocked) / len(relevant)
            points.append(projected)
        adjusted.append(replace(entry, weekly_points=tuple(points)))
    return tuple(adjusted), unavailable, returns
