"""Build trusted usage labels from a source-only official deadline archive."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import json

from fpl_engine.event_training import fixture_event_values
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.official import API


@dataclass(frozen=True)
class UsageLabel:
    player_id: int
    fixture_id: int
    week: int
    starts: int
    minutes: int
    points: int
    available_at: datetime


def official_usage_labels(path, digest):
    """Recover aligned, checked usage labels and keep receipt-time availability."""
    snapshot, captures = read_input_archive(path, digest)
    return snapshot, usage_labels(snapshot, captures)


def usage_labels(snapshot, captures):
    bootstrap_blob, origin = captures["raw_bootstrap"]
    if origin.source != API + "bootstrap-static/" or not before_deadline(origin.available_at, snapshot.deadline):
        raise ValueError("Usage history requires the official predeadline bootstrap")
    bootstrap = json.loads(bootstrap_blob)
    events = {row["id"]: row for row in bootstrap["events"]}
    fixtures = {match.fixture_id: match for match in snapshot.fixtures}
    current = {player.player_id: player.club for player in snapshot.players}
    counts = Counter((club, match.week) for match in fixtures.values() for club in (match.home, match.away))
    labels, seen = [], set()
    for name, (body, receipt) in captures.items():
        if not name.startswith("raw_event_"):
            continue
        week = int(name.removeprefix("raw_event_"))
        event = events[week]
        if (receipt.source != API + f"event/{week}/live/"
                or week >= snapshot.week or not event["finished"] or not event["data_checked"]
                or not before_deadline(receipt.available_at, snapshot.deadline)):
            raise ValueError("Usage history must be checked and available at the archived deadline")
        for row in json.loads(body)["elements"]:
            identifier = row["id"]
            if identifier not in current:
                continue
            for explanation in row["explain"]:
                match = fixtures[explanation["fixture"]]
                if match.week != week:
                    raise ValueError("Usage explanation belongs to another round")
                if current[identifier] not in (match.home, match.away):
                    continue
                key = identifier, match.fixture_id
                if key in seen:
                    raise ValueError("Duplicated usage explanation")
                seen.add(key)
                values = fixture_event_values(row, explanation,
                                              single_club_fixture=counts[current[identifier], week] == 1)
                starts, minutes = values.get("starts"), values.get("minutes")
                if starts not in (0, 1) or type(minutes) is not int or not 0 <= minutes <= 90:
                    continue
                labels.append(UsageLabel(identifier, match.fixture_id, week, starts, minutes,
                                         sum(stat["points"] for stat in explanation["stats"]),
                                         receipt.available_at))
    return tuple(sorted(labels, key=lambda row: (row.week, row.fixture_id, row.player_id)))
