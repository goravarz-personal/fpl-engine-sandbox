"""Audit dated manager observations and league workload from retained match sheets."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
import json

from fpl_engine.football import published_reports
from fpl_engine.forecast import before_deadline
from research.tools.historical_context_readiness import INDEX_SHA, ROOT, load_index
from research.tools.official_team_shots import ARCHIVES
from research.tools.opponent_components import context_coverage


@dataclass(frozen=True)
class ManagerSpell:
    club: int
    manager: str
    first_observed_kickoff: datetime
    last_observed_kickoff: datetime
    first_evidence_available_at: datetime
    preceding_manager_observed_at: datetime | None
    matches: int
    formations: dict[str, int]


def manager_spells(reports, deadline):
    """Separate consecutive observed spells without imputing appointments."""
    by_club = defaultdict(list)
    for row in published_reports(reports, deadline):
        by_club[row.club].append(row)
    result = []
    for club, matches in sorted(by_club.items()):
        buckets = []
        for row in sorted(matches, key=lambda item: (item.kickoff, item.fixture_id)):
            if not buckets or buckets[-1][-1].manager != row.manager:
                buckets.append([])
            buckets[-1].append(row)
        old = None
        for rows in buckets:
            result.append(ManagerSpell(
                club, rows[0].manager, rows[0].kickoff, rows[-1].kickoff,
                min(r.published_at for r in rows), old, len(rows),
                dict(sorted(Counter(r.formation for r in rows).items())),
            ))
            old = rows[-1].kickoff
    return result


def league_turnarounds(reports, fixtures, deadline):
    """Count kickoff intervals for positively identified appearances only."""
    appearances = defaultdict(list)
    for prior in published_reports(reports, deadline):
        for pid, minutes in prior.player_minutes:
            if minutes > 0:
                appearances[prior.club].append((prior.kickoff, pid, minutes))
    observed_sides, short_sides = 0, 0
    short = []
    for fixture in fixtures:
        if fixture.kickoff_at is None or not before_deadline(deadline, fixture.kickoff_at):
            continue
        for club in (fixture.home, fixture.away):
            latest = {}
            for kickoff, player, minutes in appearances[club]:
                if not before_deadline(kickoff, fixture.kickoff_at):
                    continue
                if player not in latest or latest[player][0] < kickoff:
                    latest[player] = kickoff, minutes
            observed_sides += bool(latest)
            before = len(short)
            for pid, (previous, minutes) in sorted(latest.items()):
                hours = (fixture.kickoff_at - previous).total_seconds() / 3600
                if 0 < hours <= 72:
                    short.append({"fixture": fixture.fixture_id, "club": club, "player": pid,
                                  "prior_league_minutes": minutes, "kickoff_gap_hours": hours})
            short_sides += len(short) > before
    return {"sides_with_positive_league_evidence": observed_sides,
            "sides_with_short_turnarounds": short_sides, "positive_short_turnarounds": short}


def run():
    snapshot, bootstrap = load_index()
    reports = []
    source = context_coverage(
        snapshot, bootstrap, team_reports=reports,
        additional_archives=[(name, ROOT / name / "captures.zip", digest)
                             for name, digest in ARCHIVES.items() if "received" in name],
    )
    spells = manager_spells(reports, snapshot.deadline)
    fixtures = [row for row in snapshot.fixtures if row.week == snapshot.week]
    return {"classification": "Verified observed league context only; no appointment dates or all-competition attendance inferred",
            "official_index_sha256": INDEX_SHA, "context_sha256": source["archive_sha256"],
            "observed_spells": [asdict(spell) for spell in spells],
            "distinct_managers": len({spell.manager for spell in spells}),
            "observed_manager_changes": sum(spell.preceding_manager_observed_at is not None for spell in spells),
            "manager_fixture_sides": len(reports),
            "league_workload": league_turnarounds(reports, fixtures, snapshot.deadline)}


if __name__ == "__main__":
    print(json.dumps(run(), default=datetime.isoformat, sort_keys=True, separators=(",", ":")))
