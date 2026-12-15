"""Timestamp-bound formation and selection transitions from completed league fixtures."""

from collections import Counter, defaultdict
import json

from fpl_engine.football import published_reports
from research.tools.historical_context_readiness import ROOT, load_index
from research.tools.official_team_shots import ARCHIVES
from research.tools.opponent_components import context_coverage


def summarize(reports, deadline):
    histories, matchups = defaultdict(list), Counter()
    for report in published_reports(reports, deadline):
        histories[report.club].append(report)
        matchups[report.manager, report.opposing_manager] += 1
    rows = []
    seen = set()
    for club, matches in sorted(histories.items()):
        by_manager = defaultdict(list)
        for row in sorted(matches, key=lambda r: (r.kickoff, r.fixture_id)):
            key = club, row.fixture_id
            if key in seen:
                raise ValueError("Repeated manager fixture side")
            seen.add(key)
            by_manager[row.manager].append(row)
        transitions = defaultdict(list)
        ordered = sorted(matches, key=lambda r: (r.kickoff, r.fixture_id))
        for before, after in zip(ordered, ordered[1:]):
            if before.manager == after.manager:
                transitions[after.manager].append((before, after))
        for manager, appearances in sorted(by_manager.items()):
            comparable = [(a, b) for a, b in transitions[manager]
                          if len(a.starters) == len(b.starters) == 11]
            rows.append({"club": club, "manager": manager, "matches": len(appearances),
                         "formations": dict(Counter(row.formation for row in appearances)),
                         "same_manager_adjacent_transitions": len(transitions[manager]),
                         "formation_changes": sum(a.formation != b.formation for a,b in transitions[manager]),
                         "comparable_lineups": len(comparable),
                         "starting_changes": sum(len(b.starters-a.starters) for a,b in comparable),
                         "substitution_entries": sum(len(row.substitute_minutes) for row in appearances)})
    return {"club_manager_profiles": rows,
            "directed_manager_meetings": [{"manager": a, "opponent_manager": b, "fixtures": n}
                                          for (a,b), n in sorted(matchups.items())]}


def run():
    snapshot, bootstrap = load_index()
    reports = []
    context = context_coverage(snapshot, bootstrap, team_reports=reports, additional_archives=[
        (name, ROOT / name / "captures.zip", digest) for name, digest in ARCHIVES.items() if "received" in name
    ])
    return {"classification": "Observed league formations and substitutions; descriptive only",
            "context_sha256": context["archive_sha256"], **summarize(reports, snapshot.deadline)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
