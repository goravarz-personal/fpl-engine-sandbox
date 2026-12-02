"""Freeze recommendations before a deadline and audit realized scoring."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from fpl_engine.chips import Chip
from fpl_engine.forecast import before_deadline
from fpl_engine.scoring import Outcome, Score, settle


def freeze_recommendation(
    path: Path, *, season: str, week: int, deadline: datetime, model_revision: str,
    input_digests: tuple[str, ...], starters: tuple[int, ...], bench: tuple[int, ...],
    captain: int, vice: int, hit_points: int = 0,
    chip: Chip | None = None, incoming: tuple[int, ...] = (), outgoing: tuple[int, ...] = (),
    expected_net_points: float | None = None,
    hypothetical_draft: bool = False,
    policy: str | None = None,
    forecast_prior_fixtures: float | None = None,
    initial_state_sha256: str | None = None,
    availability_cap: bool | None = None,
    forecasting_settings: dict | None = None,
    player_forecasts: dict[int, float | None] | None = None,
) -> str:
    """Publish a no-overwrite local artifact and return the digest for external retention."""
    if (
        not season or week < 1 or not model_revision or not input_digests
        or any(len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
               for digest in input_digests)
        or len(starters) != 11 or len(bench) != 4 or len(set(starters + bench)) != 15
        or expected_net_points is not None and not isfinite(expected_net_points)
        or len(incoming) != len(outgoing) or not set(incoming) <= set(starters + bench)
        or set(outgoing).intersection(starters + bench)
        or captain == vice or not {captain, vice} <= set(starters) or hit_points < 0
    ):
        raise ValueError("Invalid recommendation or provenance")
    now = datetime.now(timezone.utc)
    if not before_deadline(now, deadline):
        raise ValueError("Recommendation deadline has passed")
    record = {
        "schema": 1, "season": season, "week": week,
        "frozen_at": now.isoformat(), "deadline": deadline.isoformat(),
        "model_revision": model_revision, "input_digests": input_digests,
        "starters": starters, "bench": bench, "captain": captain, "vice": vice,
        "expected_net_points": expected_net_points, "hypothetical_draft": hypothetical_draft,
        "hit_points": hit_points, "chip": chip, "incoming": incoming, "outgoing": outgoing,
    }
    if player_forecasts is not None:
        if any(value is not None and not isfinite(value) for value in player_forecasts.values()):
            raise ValueError("Player forecast must be finite or missing")
        record["player_forecasts"] = player_forecasts
    if forecasting_settings is not None:
        record["forecasting_settings"] = forecasting_settings
    if availability_cap is not None:
        record["availability_cap"] = availability_cap
    if initial_state_sha256 is not None:
        record["initial_state_sha256"] = initial_state_sha256
    if forecast_prior_fixtures is not None:
        record["forecast_prior_fixtures"] = forecast_prior_fixtures
    if policy is not None:
        record["policy"] = policy
    data = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    with NamedTemporaryFile(dir=path.parent, delete=False) as pending:
        temporary = Path(pending.name)
        try:
            pending.write(data)
            pending.flush()
            os.fsync(pending.fileno())
            if not before_deadline(datetime.now(timezone.utc), deadline):
                raise ValueError("Recommendation deadline has passed")
            os.link(temporary, path)
        finally:
            temporary.unlink()
    return sha256(data).hexdigest()


def audit_recommendation(path: Path, trusted_digest: str, outcomes: dict[int, Outcome]) -> Score:
    """Score a frozen XI using finalized labels and a separately kept digest."""
    record = read_frozen(path, trusted_digest)
    deadline = datetime.fromisoformat(record["deadline"])
    frozen = datetime.fromisoformat(record["frozen_at"])
    if (
        record["schema"] != 1 or not before_deadline(frozen, deadline)
        or before_deadline(datetime.now(timezone.utc), deadline)
    ):
        raise ValueError("Audit requires a valid recommendation and an elapsed deadline")
    return settle(
        tuple(record["starters"]), tuple(record["bench"]), record["captain"],
        record["vice"], outcomes, hit_points=record["hit_points"],
        bench_boost=record.get("chip") == Chip.BENCH_BOOST,
        triple_captain=record.get("chip") == Chip.TRIPLE_CAPTAIN,
    )



def read_frozen(path: Path, trusted_digest: str) -> dict:
    data = path.read_bytes()
    if sha256(data).hexdigest() != trusted_digest:
        raise ValueError("Frozen recommendation digest mismatch")
    return json.loads(data)
