"""Read-only report from a digest-bound official bootstrap response."""

import argparse
from copy import deepcopy
from datetime import datetime, timedelta
from hashlib import sha256
import json
import re
from pathlib import Path


def report(payload, expected_digest, received_at):
    digest = sha256(payload).hexdigest()
    if digest != expected_digest or received_at.utcoffset() is None:
        raise ValueError("Expected a digest-bound bootstrap and a timezone-aware receipt")
    events = json.loads(payload)["events"]
    upcoming = [event for event in events if event["is_next"] is True]
    if len(upcoming) != 1:
        raise ValueError("Expected exactly one next official event")
    event = upcoming[0]
    deadline = datetime.fromisoformat(event["deadline_time"])
    if deadline.utcoffset() is None or received_at >= deadline or event["finished"] or event["data_checked"]:
        raise ValueError("Next event is stale or already completed")
    return {
        "bootstrap_sha256": digest,
        "received_at": received_at.isoformat(),
        "upcoming_week": event["id"],
        "official_deadline": deadline.isoformat(),
        "six_hour_window_opens": (deadline - timedelta(hours=6)).isoformat(),
        "required_authorization": "Specific origin and capture window",
        "earlier_unchecked_weeks": sorted(row["id"] for row in events if 0 < row["id"] < event["id"]
                                          and not (row["finished"] and row["data_checked"])),
        "classification": "source-only readiness",
        "authorization_asserted": False,
    }


def role_window_preview(status, template, rules, revision):
    """Return a hypothetical-pair config preview with no execution authority."""
    if status["upcoming_week"] <= 15 or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Role-window preview needs a post-GW15 origin and committed revision")
    preview = deepcopy(template)
    preview.update(week=status["upcoming_week"], deadline=status["official_deadline"],
                   model_revision=revision, horizon=1, history_weeks=8, role_window_trial=True,
                   capture_window_hours=6, rules_file=str(rules.resolve()))
    preview.pop("club_games", None)
    return preview


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bootstrap", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("received_at", type=datetime.fromisoformat)
    parser.add_argument("--role-preview", nargs=3, metavar=("TEMPLATE", "RULES", "REVISION"))
    args = parser.parse_args()
    status = report(args.bootstrap.read_bytes(), args.sha256, args.received_at)
    if args.role_preview:
        template, rules, rev = args.role_preview
        status["hypothetical_config_preview"] = role_window_preview(
            status, json.loads(Path(template).read_bytes()), Path(rules), rev
        )
    print(json.dumps(status, indent=2, sort_keys=True))
