"""Aggregate independently retained forecast digests and finalized labels."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from statistics import mean

from fpl_engine.chips import Chip
from fpl_engine.forecast import before_deadline
from fpl_engine.scoring import Outcome
from fpl_engine.weekly import audit_recommendation, read_frozen


@dataclass(frozen=True)
class FinalizedAudit:
    path: Path
    digest: str
    finalized_at: datetime
    outcomes: dict[int, Outcome]


def performance_report(entries: tuple[FinalizedAudit, ...], as_of: datetime) -> dict:
    """Score only settled games, separating missing forecast estimates."""
    results = []
    seen = set()
    for entry in entries:
        record = read_frozen(entry.path, entry.digest)
        identity = record["season"], record["week"]
        if identity in seen:
            raise ValueError("Duplicate recommendation for a season and gameweek")
        seen.add(identity)
        deadline = datetime.fromisoformat(record["deadline"])
        if not before_deadline(deadline, entry.finalized_at):
            raise ValueError("Finalized labels must postdate the deadline")
        if not before_deadline(entry.finalized_at, as_of):
            continue
        score = audit_recommendation(entry.path, entry.digest, entry.outcomes)
        results.append({
            "season": identity[0], "week": identity[1], "net_points": score.points,
            "gross_points": score.points + record["hit_points"],
            "hit_points": record["hit_points"],
            "captain_bonus": score.captain_bonus,
            "captain_points_player": score.bonus_player,
            "substitutions": [list(change) for change in score.substitutions],
            "substitution_points_delta": sum(
                entry.outcomes[added].points - entry.outcomes[removed].points
                for removed, added in score.substitutions
            ),
            "bench_boost_points": sum(entry.outcomes[p].points for p in record["bench"])
            if record.get("chip") == Chip.BENCH_BOOST else 0,
            "expected_net_points": record.get("expected_net_points"),
            "model_revision": record["model_revision"], "digest": entry.digest,
        })
    settled = sorted(results, key=lambda row: (row["season"], row["week"]))
    errors = [abs(row["net_points"] - row["expected_net_points"])
              for row in settled if row["expected_net_points"] is not None]
    return {
        "weeks": settled, "scored_weeks": len(settled), "weeks_with_estimates": len(errors),
        **{name: sum(row[name] for row in settled)
           for name in ("gross_points", "hit_points", "net_points", "captain_bonus",
                        "substitution_points_delta", "bench_boost_points")},
        "net_points_mae": mean(errors) if errors else None,
    }
