"""Test prior match-sheet persistence without inferring appointment dates."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from statistics import mean

from fpl_engine.forecast import before_deadline
from research.tools.historical_context_readiness import INDEX_SHA, ROOT, load_index
from research.tools.official_team_shots import ARCHIVES
from research.tools.opponent_components import context_coverage

ARMS = ("last_xi", "last_same_venue", "prior_three_frequency")


def predict(priors, *, home):
    last = priors[-1][0]
    same_venue = next((row for row, venue in reversed(priors) if venue == home), last)
    counts = Counter(player for row, _ in priors for player in row.starters)
    shape_counts = Counter(row.formation for row, _ in priors)
    last_used = {player: i for i, (report, _) in enumerate(priors) for player in report.starters}
    last_shape = {report.formation: i for i, (report, _) in enumerate(priors)}
    starters = sorted(counts, key=lambda pid: (-counts[pid], -last_used[pid], pid))[:11]
    formation = max(shape_counts, key=lambda shape: (shape_counts[shape], last_shape[shape]))
    return {
        "last_xi": (last.starters, last.formation),
        "last_same_venue": (same_venue.starters, same_venue.formation),
        "prior_three_frequency": (frozenset(starters), formation),
    }


def score(rows):
    return {
        "fixture_sides": len(rows),
        "arms": {
            arm: {
                "mean_correct_starters": mean(scores[arm][0] for scores, _, _ in rows),
                "exact_xi": sum(scores[arm][0] == 11 for scores, _, _ in rows),
                "exact_formation": sum(scores[arm][1] for scores, _, _ in rows),
            } for arm in ARMS
        } if rows else {},
    }


def replay(fixtures, reports, deadlines, *, strict):
    by_club = defaultdict(list)
    unknown_kickoffs = defaultdict(list)
    reports_by_key = {}
    for row in reports:
        key = row.fixture_id, row.club
        if key in reports_by_key:
            raise ValueError("Duplicate fixture side in retained match sheets")
        reports_by_key[key] = row
    for fixture in sorted(fixtures, key=lambda f: (f.kickoff_at is None, f.kickoff_at, f.fixture_id)):
        if fixture.finished is True:
            clubs = by_club if fixture.kickoff_at is not None else unknown_kickoffs
            clubs[fixture.home].append(fixture)
            clubs[fixture.away].append(fixture)
    rows = []
    venue_fallbacks = 0
    excluded = Counter()
    for club, matches in by_club.items():
        for index, target in enumerate(matches):
            actual = reports_by_key.get((target.fixture_id, club))
            if not actual or len(actual.starters) != 11 or not actual.formation:
                continue
            if any(fixture.week <= target.week for fixture in unknown_kickoffs[club]):
                excluded["completed_club_fixture_with_unknown_kickoff"] += 1
                continue
            cutoff = deadlines.get(target.week)
            if cutoff is None or not before_deadline(cutoff, target.kickoff_at):
                excluded["target_deadline_unavailable"] += 1
                continue
            prior = [f for f in matches[:index] if before_deadline(f.kickoff_at, cutoff)][-3:]
            if len(prior) < 3:
                excluded["fewer_than_three_prior_club_matches"] += 1
                continue
            history = []
            for fixture in prior:
                report = reports_by_key.get((fixture.fixture_id, club))
                if not report or len(report.starters) != 11 or not report.formation:
                    excluded["missing_prior_complete_match_sheet"] += 1
                    break
                # Completion ordering is an exploratory proxy. The strict arm
                # additionally gates on the actual retained report receipt.
                if not before_deadline(fixture.kickoff_at + timedelta(hours=3), cutoff):
                    excluded["prior_completion_not_supported"] += 1
                    break
                if strict and not before_deadline(report.published_at, cutoff):
                    excluded["prior_report_received_too_late"] += 1
                    break
                history.append((report, fixture.home == club))
            if len(history) != 3:
                continue
            at_home = target.home == club
            venue_fallbacks += not any(home == at_home for _, home in history)
            predictions = predict(history, home=at_home)
            scores = {arm: (len(xi & actual.starters), shape == actual.formation)
                      for arm, (xi, shape) in predictions.items()}
            rows.append((scores, actual.manager != history[-1][0].manager, target.week))
    return {
        "all": score(rows),
        "same_venue_fallback_targets": venue_fallbacks,
        "observed_manager_change": score([row for row in rows if row[1]]),
        "same_observed_manager": score([row for row in rows if not row[1]]),
        "by_week": {week: score([row for row in rows if row[2] == week])
                    for week in sorted({row[2] for row in rows})},
        "excluded": dict(excluded),
    }


def run():
    snapshot, bootstrap = load_index()
    deadlines = {x["id"]: datetime.fromisoformat(x["deadline_time"]) for x in bootstrap["events"]}
    reports = []
    sources = context_coverage(
        snapshot, bootstrap, team_reports=reports,
        additional_archives=[(name, ROOT / name / "captures.zip", digest)
                             for name, digest in ARCHIVES.items() if "received" in name],
    )
    return {
        "classification": "Observed match-sheet diagnostic; historical calendar and deadlines from later retained bootstrap",
        "scope": "Prior sheets forecast club XI overlap and exact formation; manager changes stratify realized targets only",
        "index_sha256": INDEX_SHA,
        "context_sha256": sources["archive_sha256"],
        "retained_fixture_sides": len(reports),
        "exploratory_completion_order": replay(snapshot.fixtures, reports, deadlines, strict=False),
        "receipt_gated_within_later_calendar": replay(snapshot.fixtures, reports, deadlines, strict=True),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
