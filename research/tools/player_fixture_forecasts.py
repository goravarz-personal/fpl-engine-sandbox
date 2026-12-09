"""Immediate per-player research vectors from retained official predeadline inputs."""

import argparse
from collections import Counter, defaultdict
import json
from statistics import mean

from fpl_engine.appearance_audit import forecast_usage
from fpl_engine.availability import operational_availability
from fpl_engine.forecast import Forecast, before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, SHA13, SHA14
from research.tools.joint_score_distribution import forecasts, quantile
from research.tools.outfield_event_ensemble import single_stats

FORM_WINDOWS = (1, 3, 5, 8, 12)
EVENTS = ("goals_scored", "assists", "clean_sheets", "saves", "bonus", "defensive_contribution",
          "yellow_cards", "red_cards", "goals_conceded", "penalties_saved")


def points_profile(pmf):
    return {
        "expected_points": sum(k*v for k, v in pmf.items()),
        "central_80_interval": [quantile(pmf, .1), quantile(pmf, .9)],
        "probability_0_to_2_points": sum(v for k, v in pmf.items() if 0 <= k <= 2),
        **{f"probability_{t}_plus": sum(v for k, v in pmf.items() if k >= t) for t in (5, 7, 10, 15)},
    }


def available_events(captures):
    stats = {}
    for name, (raw, _) in captures.items():
        if name.startswith("raw_event_"):
            stats.update(single_stats(raw))
    return stats


def event_profile(by_player, by_role, player, role):
    estimates = {}
    for field in EVENTS:
        prior = [sample[field] for sample in by_role[role] if type(sample.get(field)) is int]
        recent = [sample[field] for sample in by_player[player][-5:] if type(sample.get(field)) is int]
        if prior:
            estimates[field] = {"mean": (sum(recent)+3*mean(prior))/(len(recent)+3),
                                "player_support": len(recent), "position_support": len(prior)}
    return estimates


def run_origin(path, digest):
    snapshot, captures = read_input_archive(path, digest)
    fixtures = {f.fixture_id: f for f in snapshot.fixtures}
    labels = [r for r in usage_labels(snapshot, captures) if fixtures[r.fixture_id].kickoff_at is not None
              and before_deadline(fixtures[r.fixture_id].kickoff_at, r.available_at)]
    labels.sort(key=lambda r: (fixtures[r.fixture_id].kickoff_at, r.fixture_id, r.player_id))
    counts_by_club_week = Counter((club, f.week) for f in snapshot.fixtures for club in (f.home, f.away))
    pmfs = forecasts(snapshot, captures)
    usage = forecast_usage(snapshot, labels)
    market = {p.player_id: p for p in snapshot.players}
    owners, positions, form = defaultdict(list), defaultdict(list), defaultdict(list)
    observed = available_events(captures)
    for item in labels:
        fid, pid = item.fixture_id, item.player_id
        form[pid].append(item)
        events = (observed.get((pid, fid), {}) if counts_by_club_week[market[pid].club, item.week] == 1
                  else {})
        owners[pid].append(events)
        positions[market[pid].position].append(events)
    calendar = defaultdict(list)
    for f in snapshot.fixtures:
        if f.week == snapshot.week:
            calendar[f.home].append(f)
            calendar[f.away].append(f)
    bootstrap = json.loads(captures["raw_bootstrap"][0])
    candidates = tuple(Forecast(player, (float(len(calendar[player.club])),))
                       for player in snapshot.players)
    _, unavailable, _ = operational_availability(candidates, snapshot, bootstrap,
                                                captures["raw_bootstrap"][1].available_at, 1)
    players = []
    for pid, player in market.items():
        slots = []
        for fixture in sorted(calendar[player.club], key=lambda f: f.fixture_id):
            details = usage.get((pid, fixture.fixture_id), {}).get("last_five_shrunk")
            probabilities = pmfs.get(pid, {}).get("minutes_hurdle")
            status = ("confirmed_unavailable" if pid in unavailable else
                      "unknown_calendar" if snapshot.week not in snapshot.covered_weeks else
                      "unknown_kickoff" if fixture.kickoff_at is None else
                      "double_usage_unresolved" if len(calendar[player.club]) > 1 else
                      "supported" if details and probabilities else "insufficient_history")
            prediction = None
            if status == "supported":
                prediction = points_profile(probabilities) | {
                    "expected_minutes": details["expected_minutes"],
                    "probability_start": details["probability_start"],
                    "probability_sixty": details["probability_sixty"],
                    "events": event_profile(owners, positions, pid, player.position),
                    "points_model": "minutes_hurdle",
                    "player_history_count": len(form[pid]),
                    "fallback": "position_prior" if not form[pid] else None,
                }
            home = fixture.home == player.club
            slots.append({"fixture_id": fixture.fixture_id, "venue": "home" if home else "away",
                          "opponent": fixture.away if home else fixture.home, "status": status,
                          "prediction": prediction})
        calendar_status = ("unknown" if snapshot.week not in snapshot.covered_weeks else
                           "assigned" if slots else "blank")
        history_window = {}
        for size in FORM_WINDOWS:
            recent = form[pid][-size:]
            if recent:
                history_window[size] = {"fixtures": len(recent), "complete": len(recent) == size,
                                        "points_mean": mean(r.points for r in recent),
                                        "minutes_mean": mean(r.minutes for r in recent)}
        round_points = 0.0 if calendar_status == "blank" else None
        if len(slots) == 1 and slots[0]["prediction"] is not None:
            round_points = slots[0]["prediction"]["expected_points"]
        players.append({"player": pid, "position": player.position, "club": player.club,
                        "calendar_status": calendar_status, "round_expected_points": round_points,
                        "form": history_window, "fixture_slots": slots})
    counts = Counter(slot["status"] for player in players for slot in player["fixture_slots"])
    return {"classification": "Archived fixture research forecast; not an independently sealed packet",
            "source_sha256": digest, "week": snapshot.week, "players": players, "fixture_coverage": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    results = [run_origin(p, s) for p, s in ((GW13, SHA13), (GW14, SHA14))]
    if not args.full:
        for row in results:
            players = row.pop("players")
            row["players"] = len(players)
            row["complete_form_windows"] = dict(Counter(size for p in players for size, summary in p["form"].items()
                                                       if summary["complete"]))
    print(json.dumps(results, sort_keys=True, separators=(",", ":")))
