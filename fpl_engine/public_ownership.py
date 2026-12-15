"""Reconstruct purchase bases from public records for a published deadline squad."""

from collections import defaultdict
from datetime import datetime, timezone


def _timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        raise ValueError("Public history timestamps must include a UTC offset")
    return stamp.astimezone(timezone.utc)


def reconstruct_purchase_bases(picks, transfers, chips, *, event, deadline):
    """Return public deadline purchase evidence, with None for unresolved bases.

    The caller supplies the official deadline and a complete published chip
    ledger. This cannot establish current ownership, bank, or free transfers.
    Official transfer costs are integer tenths of a million.
    """
    cutoff = _timestamp(deadline)
    player_ids = [row["element"] for row in picks]
    if len(player_ids) != 15 or len(set(player_ids)) != 15:
        raise ValueError("A published squad must contain 15 distinct players")
    free_hits = {row["event"] for row in chips if row["name"] == "freehit"}
    if event in free_hits:
        raise ValueError("Free Hit picks show a temporary squad")

    activity = defaultdict(list)
    for row in transfers:
        if row["event"] > event or row["event"] in free_hits:
            continue
        stamp = _timestamp(row["time"])
        if stamp > cutoff:
            continue
        activity[row["element_out"]].append((stamp, None))
        activity[row["element_in"]].append((stamp, row["element_in_cost"]))

    result = {}
    for player_id in player_ids:
        history = activity[player_id]
        latest = max((stamp for stamp, _ in history), default=None)
        values = {cost for stamp, cost in history if stamp == latest}
        cost = values.pop() if len(values) == 1 else None
        result[player_id] = cost if type(cost) is int and cost > 0 else None
    return result
