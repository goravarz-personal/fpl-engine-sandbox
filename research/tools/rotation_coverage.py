"""Describe checked, consecutively observed lineup rotation at the GW14 origin."""
from collections import defaultdict
import json
from statistics import mean

from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.opponent_components import context_coverage


def rotation_summary(snapshot, reports):
    calendar = defaultdict(list)
    for fixture in snapshot.fixtures:
        if fixture.finished is True and fixture.kickoff_at and fixture.kickoff_at < snapshot.deadline:
            for club in (fixture.home, fixture.away):
                calendar[club].append(fixture)
    by_fixture = {(report.club, report.fixture_id): report for report in reports}
    groups = defaultdict(list)
    for club, matches in calendar.items():
        ordered = sorted(matches, key=lambda match: match.kickoff_at)
        for earlier, later in zip(ordered, ordered[1:]):
            a = by_fixture.get((club, earlier.fixture_id))
            b = by_fixture.get((club, later.fixture_id))
            if not a or not b or not a.manager or a.manager != b.manager:
                continue
            if len(a.starters) != 11 or len(b.starters) != 11:
                continue
            gap_hours = (later.kickoff_at - earlier.kickoff_at).total_seconds() / 3600
            label = "at_most_72_hours" if gap_hours <= 72 else "over_72_hours"
            later_minutes = dict(b.player_minutes)
            groups[label].append({
                "club": club, "earlier_fixture": earlier.fixture_id, "later_fixture": later.fixture_id,
                "gap_hours": gap_hours, "starter_changes": len(a.starters - b.starters),
                "formation_changed": a.formation != b.formation,
                "previous_starter_minutes": [later_minutes.get(p) for p in sorted(a.starters)],
            })
    return {label: {"pairs": len(rows), "clubs": len({row["club"] for row in rows}),
                    "starter_changes_mean": mean(row["starter_changes"] for row in rows),
                    "formation_changes": sum(row["formation_changed"] for row in rows),
                    "rows": rows} for label, rows in sorted(groups.items())}


def run():
    snapshot, captures = read_input_archive(GW14, SHA14)
    reports = []
    evidence = context_coverage(snapshot, json.loads(captures["raw_bootstrap"][0]), team_reports=reports)
    return {"classification": "Receipt-gated descriptive sample, no historical forecast",
            "origin": snapshot.week, "source_sha256": SHA14,
            "archive_sha256": evidence["archive_sha256"], "team_reports": len(reports),
            "rest_type": "Premier League kickoff spacing only",
            "rotation": rotation_summary(snapshot, reports)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
