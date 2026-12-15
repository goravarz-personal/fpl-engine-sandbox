"""Read-only report from a digest-bound official bootstrap response."""

import argparse
from collections import Counter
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


def calendar_check(status, payload, digest, received_at, club_ids):
    deadline = datetime.fromisoformat(status["official_deadline"])
    if (sha256(payload).hexdigest() != digest or received_at.utcoffset() is None
            or received_at >= deadline):
        raise ValueError("Fixture receipt must be digest-bound and predeadline")
    target = [r for r in json.loads(payload) if r["event"] == status["upcoming_week"]]
    ids = {r["id"] for r in target}
    if len(ids) != len(target):
        raise ValueError("Duplicate scheduled fixture")
    clubs = Counter()
    unknown = 0
    for row in target:
        home, away = row["team_h"], row["team_a"]
        if home == away or not {home, away} <= club_ids:
            raise ValueError("Fixture references an invalid club")
        clubs.update((home, away))
        kickoff = datetime.fromisoformat(row["kickoff_time"]) if row["kickoff_time"] else None
        if kickoff is None or kickoff.utcoffset() is None or kickoff <= deadline or row["finished"]:
            unknown += 1
    return {"sha256": digest, "received_at": received_at.isoformat(),
            "scheduled_fixtures": len(target), "unknown_or_stale_kickoffs": unknown,
            "blank_clubs": sorted(club_ids - clubs.keys()),
            "double_clubs": sorted(club for club, n in clubs.items() if n > 1),
            "complete_single_fixture_slate": bool(club_ids) and set(clubs) == club_ids
            and all(n == 1 for n in clubs.values()) and unknown == 0}


def role_window_preview(status, template, rules, revision):
    """Return a hypothetical-pair config preview with no execution authority."""
    calendar = status.get("fixtures")
    if calendar is not None and not calendar["complete_single_fixture_slate"]:
        raise ValueError("Role-window preview requires a verified single-fixture slate")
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
    parser.add_argument("--fixtures", nargs=3, metavar=("BODY", "SHA256", "RECEIVED_AT"))
    args = parser.parse_args()
    raw = args.bootstrap.read_bytes()
    status = report(raw, args.sha256, args.received_at)
    if args.fixtures:
        path, digest, timestamp = args.fixtures
        status["fixtures"] = calendar_check(status, Path(path).read_bytes(), digest,
                                            datetime.fromisoformat(timestamp),
                                            {r["id"] for r in json.loads(raw)["teams"]})
    if args.role_preview:
        template, rules, rev = args.role_preview
        status["hypothetical_config_preview"] = role_window_preview(
            status, json.loads(Path(template).read_bytes()), Path(rules), rev
        )
    print(json.dumps(status, indent=2, sort_keys=True))
