"""Report fixture scoring coverage from digest-pinned official input archives."""

import json
from collections import Counter

from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.position_event_forecasts import run_origin


def summarize(report, snapshot):
    schedules = {}
    for fixture in sorted(snapshot.fixtures, key=lambda f: (f.week, f.kickoff_at or snapshot.deadline, f.fixture_id)):
        if fixture.week >= snapshot.week and fixture.kickoff_at is not None and before_deadline(
                snapshot.deadline, fixture.kickoff_at):
            for club in (fixture.home, fixture.away):
                schedules.setdefault(club, []).append(fixture.fixture_id)

    coverage = {}
    for name, point_field in (("next_fixtures", "component_points"),
                              ("outfield_fixtures", "total_points")):
        fixtures = {}
        for market_player in snapshot.players:
            if (market_player.position == "GK") == (name == "next_fixtures"):
                for fixture_id in schedules.get(market_player.club, ())[:5]:
                    fixtures.setdefault(fixture_id, Counter())["scheduled_players"] += 1
        gaps = Counter()
        player_reasons = report.get("coverage_reasons", {})
        for market_player in snapshot.players:
            if (market_player.position == "GK") != (name == "next_fixtures"):
                continue
            pid = market_player.player_id
            rows = {row["fixture_id"]: row for row in report["vectors"].get(pid, {}).get(name, ())}
            for fixture_id in schedules.get(market_player.club, ())[:5]:
                row = rows.get(fixture_id)
                if row is None or row.get(point_field) is None:
                    reasons = (player_reasons.get(pid) or ["missing_component_preview"]) if row is None else [
                        "missing_venue_score_evidence" if row.get("expected_minutes") is None else
                        "missing_event_component_evidence"]
                    gaps["+".join(reasons)] += 1
            for row in rows.values():
                if row["fixture_id"] not in schedules.get(market_player.club, ())[:5]:
                    continue
                counts = fixtures.setdefault(row["fixture_id"], Counter())
                counts["rows"] += 1
                if row.get(point_field) is not None:
                    counts["scored"] += 1
        coverage[name] = {
            "rows": sum(c["rows"] for c in fixtures.values()),
            "scored": sum(c["scored"] for c in fixtures.values()),
            "scheduled_players": sum(c["scheduled_players"] for c in fixtures.values()),
            "unscored_slot_reasons": dict(sorted(gaps.items())),
            "fixtures": {fid: {key: counts[key] for key in ("rows", "scored", "scheduled_players")}
                         for fid, counts in sorted(fixtures.items())},
        }
    return {"week": report["week"], "sources": report["sources"],
            "linked_appearances": report["eligible_linked_appearances"], "coverage": coverage}


def run():
    return {"classification": "Archived source coverage only",
            "origins": [summarize(run_origin(path, digest, keeper_preview=True, score_outfield=True,
                                             diagnose_coverage=True),
                                  read_input_archive(path, digest)[0])
                        for path, digest in ((GW13, SHA13), (GW14, SHA14))]}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
