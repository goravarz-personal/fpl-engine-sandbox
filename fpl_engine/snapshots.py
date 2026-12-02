"""Admit normalized snapshots against independently supplied evidence."""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json

from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.forecast import Fixture, Observation, Player, before_deadline


@dataclass(frozen=True)
class CaptureEvidence:
    source: str
    revision: str
    digest: str
    captured_at: datetime
    available_at: datetime
    availability_record: str

    def read(self, payload: bytes, deadline: datetime) -> dict:
        """Verify content and timing against an evidence record trusted by the caller."""
        if not all(value.strip() for value in (self.source, self.revision, self.availability_record)):
            raise ValueError("Capture requires source, revision and independent availability evidence")
        if sha256(payload).hexdigest() != self.digest:
            raise ValueError("Capture digest mismatch")
        if (
            not before_deadline(self.captured_at, deadline)
            or not before_deadline(self.available_at, deadline)
            or self.available_at < self.captured_at
        ):
            raise ValueError("Capture must be collected and available before the deadline")
        data = json.loads(payload)
        if not isinstance(data, dict):
            raise ValueError("Capture payload must be a JSON object")
        return data


def load_deadline(
    *,
    season: str,
    week: int,
    deadline: datetime,
    players: tuple[bytes, CaptureEvidence],
    fixtures: tuple[bytes, CaptureEvidence],
    history: tuple[bytes, CaptureEvidence],
    final_week: int = 38,
) -> DeadlineSnapshot:
    """Join versioned player, fixture and prior-result artifacts before planning."""
    def read(capture):
        payload, evidence = capture
        data = evidence.read(payload, deadline)
        if data["season"] != season:
            raise ValueError("Capture season mismatch")
        return data

    people, schedule, results = map(read, (players, fixtures, history))
    if people["week"] != week:
        raise ValueError("Player capture does not match the requested gameweek")
    if results["through_week"] >= week or any(
        row["week"] > results["through_week"] for row in results["observations"]
    ):
        raise ValueError("Result capture includes target or later gameweeks")
    coverage = frozenset(schedule["covered_weeks"])
    if any(
        entry["home"] == entry["away"] or entry["week"] not in coverage
        for entry in schedule["fixtures"]
    ):
        raise ValueError("Fixture must have distinct clubs and a covered gameweek")
    fixtures_normalized = []
    for raw in schedule["fixtures"]:
        row = dict(raw)
        if row.get("kickoff_at") is not None:
            kickoff = datetime.fromisoformat(row["kickoff_at"])
            if kickoff.utcoffset() is None:
                raise ValueError("Fixture kickoff requires an explicit UTC offset")
            row["kickoff_at"] = kickoff
        fixtures_normalized.append(Fixture(**row))
    return DeadlineSnapshot(
        week, deadline, players[1].available_at, fixtures[1].available_at,
        tuple(Player(**row) for row in people["players"]),
        tuple(fixtures_normalized),
        coverage,
        tuple(Observation(**row, available_at=history[1].available_at)
              for row in results["observations"]),
        final_week, season,
    )


def load_deadline_release(
    manifest: bytes, evidence: CaptureEvidence, payloads: dict[str, bytes], *,
    season: str, week: int, deadline: datetime, final_week: int = 38,
) -> DeadlineSnapshot:
    """Load an atomic historical release anchored by a caller-trusted manifest."""
    from dataclasses import replace

    release = evidence.read(manifest, deadline)
    if (release["season"], release["week"], datetime.fromisoformat(release["deadline"])) != (
        season, week, deadline
    ):
        raise ValueError("Historical release does not match the requested origin")
    if release["revision"] != evidence.revision:
        raise ValueError("Historical release revision does not match evidence")
    kinds = {"players", "fixtures", "history"}
    digests = release["sha256"]
    if set(payloads) != kinds or set(digests) != kinds:
        raise ValueError("Historical release requires one player, fixture and history payload")
    return load_deadline(
        season=season, week=week, deadline=deadline, final_week=final_week,
        **{name: (payloads[name], replace(evidence, digest=digests[name])) for name in kinds},
    )
