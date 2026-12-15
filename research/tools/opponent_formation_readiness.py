"""Quantify prior opponent-formation matchup support without using target shapes."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from statistics import mean

from fpl_engine.forecast import before_deadline
from research.tools.historical_context_readiness import INDEX_SHA, ROOT, load_index
from research.tools.official_team_shots import ARCHIVES
from research.tools.opponent_components import context_coverage


def compare(fixtures, reports, deadlines, *, strict):
    eligible = [f for f in fixtures if f.finished is True and f.kickoff_at is not None]
    lineups = {(r.fixture_id, r.club): r for r in reports if r.formation and len(r.starters) == 11}
    if len(lineups) != sum(bool(r.formation) and len(r.starters) == 11 for r in reports):
        raise ValueError("Duplicate verified tactical sheet")
    selections = defaultdict(list)
    for f in sorted(eligible, key=lambda m: (m.kickoff_at, m.fixture_id)):
        for club, opponent in ((f.home, f.away), (f.away, f.home)):
            report = lineups.get((f.fixture_id, club))
            if report:
                selections[club].append((f, report, opponent))

    def earlier(club, cutoff):
        return [(f, report, opponent) for f, report, opponent in selections[club]
                if before_deadline(f.kickoff_at + timedelta(hours=3), cutoff)
                and (not strict or before_deadline(report.published_at, cutoff))]

    counts, outcomes = Counter(), []
    for club, matches in selections.items():
        for target, actual, opponent in matches:
            cutoff = deadlines.get(target.week)
            if cutoff is None or not before_deadline(cutoff, target.kickoff_at):
                continue
            prior, opposition = earlier(club, cutoff), earlier(opponent, cutoff)
            if len(prior) < 3 or not opposition:
                counts["missing_prior_sheet_support"] += 1
                continue
            anticipated = opposition[-1][1].formation
            current_manager = prior[-1][1].manager
            matched = []
            for match, used, rival in prior:
                if current_manager is None or used.manager != current_manager:
                    continue
                past_cutoff = deadlines.get(match.week)
                past_rival = earlier(rival, past_cutoff) if past_cutoff else []
                if past_rival and past_rival[-1][1].formation == anticipated:
                    matched.append(used.formation)
            base = prior[-1][1].formation
            distinct = len(matched) >= 2
            tactical = max(reversed(matched), key=matched.count) if distinct else base
            outcomes.append((base == actual.formation, tactical == actual.formation, distinct))
    return {"eligible_target_sides": len(outcomes), "matched_with_two_earlier_opponent_shapes": sum(r[2] for r in outcomes),
            "latest_correct": sum(r[0] for r in outcomes), "conditional_correct": sum(r[1] for r in outcomes),
            "supported_paired_accuracy_delta": mean(int(b) - int(a) for a, b, ok in outcomes if ok)
            if any(r[2] for r in outcomes) else None, "exclusions": dict(counts)}


def run():
    snapshot, raw = load_index()
    deadlines = {e["id"]: datetime.fromisoformat(e["deadline_time"]) for e in raw["events"]}
    reports = []
    sources = context_coverage(snapshot, raw, team_reports=reports, additional_archives=[
        (name, ROOT / name / "captures.zip", digest) for name, digest in ARCHIVES.items() if "received" in name])
    return {"classification": "Formation persistence diagnostic on later archived calendar; no forecast or direct player duel",
            "index_sha256": INDEX_SHA, "context_sha256": sources["archive_sha256"],
            "exploratory": compare(snapshot.fixtures, reports, deadlines, strict=False),
            "strict_receipts": compare(snapshot.fixtures, reports, deadlines, strict=True)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
