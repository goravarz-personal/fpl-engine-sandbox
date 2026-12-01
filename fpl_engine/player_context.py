"""Validate player interactions and workloads without inferring missing coverage."""

from datetime import datetime, timedelta
from math import isfinite

from fpl_engine.forecast import before_deadline


def load_player_context(payload, evidence, *, season, deadline):
    """Read a trusted normalized receipt of explicit interactions and workload rows."""
    context = evidence.read(payload, deadline)
    if context["season"] != season:
        raise ValueError("Player context season mismatch")
    duel_ids = set()
    duels = []
    for row in context.get("duels", ()):
        occurred = datetime.fromisoformat(row["occurred_at"])
        key = row["fixture_id"], row["interaction_id"]
        participants = row["participants"]
        if (not row["interaction_id"] or key in duel_ids or len(participants) != 2
                or len({item["club"] for item in participants}) != 2
                or len({item["player"] for item in participants}) != 2
                or any(not item["source_event_id"] for item in participants)
                or len({item["source_event_id"] for item in participants}) != 2):
            raise ValueError("A direct interaction requires two explicitly linked opposing events")
        if not before_deadline(occurred, evidence.captured_at):
            raise ValueError("A direct interaction must occur before capture")
        duel_ids.add(key)
        duels.append(row)

    workload = {}
    for row in context.get("workloads", ()):
        key = row["player"], row["competition"]
        start = datetime.fromisoformat(row["coverage_start"])
        end = datetime.fromisoformat(row["coverage_end"])
        if (key in workload or not row["competition"] or not before_deadline(start, end)
                or before_deadline(evidence.captured_at, end)):
            raise ValueError("Invalid workload coverage interval")
        matches = {}
        for match in row["matches"]:
            played = datetime.fromisoformat(match["played_at"])
            minutes = match["minutes"]
            if (match["fixture_id"] in matches or before_deadline(played, start)
                    or not before_deadline(played, end)
                    or not isfinite(minutes) or not 0 <= minutes <= 150):
                raise ValueError("Invalid workload match within declared coverage")
            matches[match["fixture_id"]] = played, minutes
        workload[key] = start, end, tuple(matches.values())
    return tuple(duels), workload


def total_minutes(workload, player, competition, end, *, days=7):
    """Return unknown unless the requested interval is entirely covered."""
    if days <= 0:
        raise ValueError("Workload interval must be positive")
    if (player, competition) not in workload:
        return None
    start = end - timedelta(days=days)
    lower, upper, matches = workload[player, competition]
    if before_deadline(start, lower) or before_deadline(upper, end):
        return None
    return sum(minutes for played, minutes in matches if start <= played < end)
