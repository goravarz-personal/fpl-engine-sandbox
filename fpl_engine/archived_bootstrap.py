"""Read price observations backed by Internet Archive CDX and Memento evidence."""
from base64 import b32encode
from datetime import datetime, timezone
from gzip import decompress
from hashlib import sha1, sha256
import json

from fpl_engine.forecast import before_deadline


OFFICIAL_BOOTSTRAP = "https://fantasy.premierleague.com/api/bootstrap-static/"


def archived_prices(raw, receipt, cdx, week):
    """Return dated prices for the archived next round, with no fixture inference."""
    captured = datetime.fromisoformat(receipt["memento"])
    if captured.utcoffset() is None:
        raise ValueError("Archive timestamp must have an offset")
    stamp = captured.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")
    expected_url = f"https://web.archive.org/web/{stamp}id_/{OFFICIAL_BOOTSTRAP}"
    archived_digest = b32encode(sha1(raw).digest()).decode()
    if (
        receipt["http"] != 200
        or receipt["source_url"] != expected_url
        or receipt["sha256"] != sha256(raw).hexdigest()
        or receipt["cdx_digest"] != archived_digest
        or not any(
            row[1] == stamp and row[2] == OFFICIAL_BOOTSTRAP and row[4] == "200"
            and row[5] == archived_digest for row in cdx[1:]
        )
    ):
        raise ValueError("Archived official bootstrap differs from its source evidence")

    payload = json.loads(decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)
    next_events = [event for event in payload["events"] if event["is_next"] is True]
    if len(next_events) != 1 or next_events[0]["id"] != week:
        raise ValueError("Archived advice requires the recorded next event")
    deadline = datetime.fromisoformat(next_events[0]["deadline_time"])
    if not before_deadline(captured, deadline):
        raise ValueError("Archived price capture was not available at the deadline")
    prices = {}
    for row in payload["elements"]:
        player, price = row["id"], row["now_cost"]
        if type(player) is not int or player < 1 or type(price) is not int or price < 1 or player in prices:
            raise ValueError("Invalid or duplicate archived price identity")
        prices[player] = price
    if not prices:
        raise ValueError("Archived price capture contains no players")
    return captured, deadline, prices
