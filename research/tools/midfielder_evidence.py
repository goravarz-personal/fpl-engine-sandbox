"""Receipt-bound opponent inputs and immutable hypothetical ownership records."""
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile
import os

from fpl_engine.captaincy import select_captains
from fpl_engine.forecast import Forecast, before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.official import API, check_finalized_event
from fpl_engine.settlement import json_bytes
from fpl_engine.transfers import SquadState
from ops.evidence_packet import verify_recovery
from research.tools.prospective_midfielder import POLICIES, admitted_origin, pair_projections, plan_pair


def _official(captures, name, endpoint):
    body, evidence = captures[name]
    if evidence.source != API + endpoint:
        raise ValueError("Opponent data must have an exact official FPL source")
    return body, evidence


def opponent_ratios(current_archive, digest, historical_archives):
    """Join historical deadline positions with later, officially checked fixture stats."""
    snapshot, captures = read_input_archive(current_archive, digest)
    bootstrap = json.loads(_official(captures, "raw_bootstrap", "bootstrap-static/")[0])
    checked = {e["id"] for e in bootstrap["events"] if e["finished"] and e["data_checked"]}
    fixture_rows = json.loads(_official(captures, "raw_fixtures", "fixtures/")[0])
    groups, totals, evidence = defaultdict(list), [], {}
    for path, old_digest in historical_archives:
        old, old_captures = read_input_archive(path, old_digest)
        if (old.season != snapshot.season or old.week >= snapshot.week or old.week not in checked
                or old.week in evidence or not before_deadline(old.deadline, snapshot.deadline)):
            raise ValueError("Opponent history requires distinct prior checked official events")
        _official(old_captures, "raw_bootstrap", "bootstrap-static/")
        _official(old_captures, "raw_fixtures", "fixtures/")
        past_event, receipt = _official(captures, f"raw_event_{old.week}", f"event/{old.week}/live/")
        if not before_deadline(receipt.available_at, snapshot.deadline):
            raise ValueError("Opponent result became available after the deadline")
        prior = {p.player_id: p.club for p in old.players if p.position == "MID"}
        checked_rows = defaultdict(set)
        for element in json.loads(past_event)["elements"]:
            player = element["id"]
            if player in prior:
                for item in element["explain"]:
                    checked_rows[item["fixture"]].add(player)
        scheduled = {f.fixture_id: (f.home, f.away, f.kickoff_at)
                     for f in old.fixtures if f.week == old.week}
        for fixture in fixture_rows:
            number = fixture["id"]
            if not fixture["finished"] or fixture["event"] != old.week or number not in scheduled:
                continue
            home, away, kickoff = scheduled[number]
            if ((home, away, kickoff) != (fixture["team_h"], fixture["team_a"],
                                         datetime.fromisoformat(fixture["kickoff_time"]))
                    or not before_deadline(old.deadline, kickoff)):
                continue
            metrics = {r["identifier"]: r for r in fixture["stats"]}
            if not {"goals_scored", "assists"} <= metrics.keys():
                continue
            for club, opponent, side in ((home, away, "h"), (away, home, "a")):
                players = {p for p in checked_rows[number] if prior[p] == club}
                if not players:
                    continue
                involved = [r for metric in ("goals_scored", "assists") for r in metrics[metric][side]]
                opposing = [r for metric in ("goals_scored", "assists")
                            for r in metrics[metric]["a" if side == "h" else "h"]]
                if any(row["element"] in players for row in opposing):
                    raise ValueError("Historical position source conflicts with scorer club")
                counts = defaultdict(int)
                for row in involved:
                    if row["element"] in players:
                        counts[row["element"]] += row["value"]
                total = sum(counts.values())
                groups[opponent, side == "h"].append(total / len(players))
                totals.extend(counts[p] for p in players)
        evidence[old.week] = old_digest
    if not totals or not any(totals):
        raise ValueError("No identified goals and assists in checked opponent history")
    league = sum(totals) / len(totals)
    ratios = {key: max(.85, min(1.15, (sum(rows) + 10 * league) / ((len(rows) + 10) * league)))
              for key, rows in groups.items() if len(rows) >= 5}
    if not ratios:
        raise ValueError("No opponent and venue has the predeclared five-fixture coverage")
    return ratios, {"current_archive": digest, "historical_archives": evidence,
                    "fixture_counts": {f"{club}:{int(home)}": len(rows)
                                       for (club, home), rows in groups.items()}}


def _seal(path, value):
    raw = json_bytes(value)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink()
    return sha256(raw).hexdigest()


def _read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Ownership chain digest mismatch")
    return json.loads(raw)


def register(path, *, season, reserved_weeks, opening_week, first_deadline, now):
    if (len(reserved_weeks) != 3 or sorted(set(reserved_weeks)) != list(reserved_weeks)
            or reserved_weeks[0] != 15 or not reserved_weeks[-1] < opening_week <= 35
            or not before_deadline(now, first_deadline)):
        raise ValueError("Midfielder registration requires a distinct future four-round block")
    return _seal(path, {"season": season, "reserved_weeks": list(reserved_weeks),
                        "opening_week": opening_week, "first_deadline": first_deadline.isoformat(),
                        "registered_at": now.isoformat(), "budget_tenths": 1000, "opening_free": 1,
                        "policies": POLICIES, "free_only": True, "chips": []})


def prior_states(registration, registration_digest, week, predecessor=None):
    manifest = _read(registration, registration_digest)
    first = manifest["opening_week"]
    if not first <= week < first + 4 or (week == first) != (predecessor is None):
        raise ValueError("Matched ownership cannot skip or restart a registered round")
    if predecessor is None:
        return None
    entry = _read(*predecessor)
    if entry["week"] != week - 1 or entry["registration"] != registration_digest:
        raise ValueError("Predecessor belongs to another ownership chain")
    return {name: SquadState(tuple(map(tuple, row["purchase_prices"])), row["bank_tenths"],
                             row["free_transfers"]) for name, row in entry["states"].items()}


def _seal_round(path, registration, registration_digest, snapshot, opponent, decisions, now,
               *, predecessor=None):
    manifest = _read(registration, registration_digest)
    prior_states(registration, registration_digest, snapshot.week, predecessor)
    if (snapshot.season != manifest["season"]
            or not snapshot.deadline - timedelta(hours=6) <= now < snapshot.deadline
            or not before_deadline(datetime.fromisoformat(manifest["registered_at"]), snapshot.players_captured_at)
            or (predecessor is None and snapshot.deadline.isoformat() != manifest["first_deadline"])
            or set(decisions) != set(POLICIES) or any(row.hit_points for row in decisions.values())):
        raise ValueError("Cannot seal an unmatched, paid or late ownership round")
    return _seal(path, {"registration": registration_digest, "week": snapshot.week,
                        "deadline": snapshot.deadline.isoformat(), "frozen_at": now.isoformat(),
                        "predecessor": predecessor[1] if predecessor else None,
                        "opponent": opponent, "states": {k: asdict(v.state) for k, v in decisions.items()},
                        "decisions": {k: asdict(v) for k, v in decisions.items()}})


def recent_five(snapshot):
    """Carry the preregistered per-Gameweek form into a verified as-of calendar."""
    eligible = {p.player_id: p for p in snapshot.players}
    totals = defaultdict(lambda: defaultdict(int))
    for observation in snapshot.history:
        if (observation.player_id in eligible and observation.week < snapshot.week
                and before_deadline(observation.available_at, snapshot.deadline)):
            totals[observation.player_id][observation.week] += observation.points
    recent = {p: [weeks[w] for w in sorted(weeks)[-5:]] for p, weeks in totals.items()}
    fallback = defaultdict(list)
    for player, points in recent.items():
        fallback[eligible[player].position].extend(points)
    playing = {club for match in snapshot.fixtures if match.week == snapshot.week
               for club in (match.home, match.away)}
    forecasts = []
    for player in snapshot.players:
        past = recent.get(player.player_id) or fallback[player.position]
        points = 0.0 if player.club not in playing else mean(past) if past else None
        forecasts.append(Forecast(player, (points,)))
    return tuple(forecasts)


def _published(path, digest, anchor, cutoff):
    ledger, run_id, attempt, repository_id = anchor
    receipt = verify_recovery(ledger, run_id, attempt, repository_id)
    name = path.resolve().relative_to(ledger.resolve()).as_posix()
    if (receipt["files"].get(name) != digest or not name.startswith("ownership/")
            or not before_deadline(datetime.fromisoformat(receipt["observed_at"]), cutoff)):
        raise ValueError("Ownership evidence must be independently published before the next capture")


def prepare_round(path, registration, registration_digest, source, digest, historical_archives,
                  *, week, registration_anchor, predecessor=None, predecessor_anchor=None):
    """Build and seal a matched round from trusted digests in its actual window."""
    manifest = _read(registration, registration_digest)
    previous = prior_states(registration, registration_digest, week, predecessor)
    snapshot, captures = read_input_archive(source, digest)
    now = datetime.now(timezone.utc)
    if not snapshot.deadline - timedelta(hours=6) <= now < snapshot.deadline:
        raise ValueError("Outside the separately registered ownership window")
    if any(evidence.available_at > now for _, evidence in captures.values()):
        raise ValueError("A capture is dated after the ownership plan")
    admitted_origin(source, digest, season=manifest["season"], week=week,
                    reserved_weeks=tuple(manifest["reserved_weeks"]), opening_week=manifest["opening_week"],
                    previous_week=week - 1 if predecessor else None)
    first_capture = min(evidence.captured_at for _, evidence in captures.values())
    _published(registration, registration_digest, registration_anchor, first_capture)
    if predecessor:
        if predecessor_anchor is None:
            raise ValueError("Previous ownership needs its independent publication receipt")
        _published(*predecessor, predecessor_anchor, first_capture)
    bootstrap, _ = _official(captures, "raw_bootstrap", "bootstrap-static/")
    official = json.loads(bootstrap)
    next_events = [row for row in official["events"] if row["is_next"]]
    if (len(next_events) != 1 or next_events[0]["id"] != week
            or datetime.fromisoformat(next_events[0]["deadline_time"]) != snapshot.deadline):
        raise ValueError("Ownership source must be for the official next event")
    if predecessor:
        entry = _read(*predecessor)
        check_finalized_event({"season": snapshot.season, "week": week - 1,
                               "deadline": entry["deadline"]}, bootstrap)
        event, _ = _official(captures, f"raw_event_{week - 1}", f"event/{week - 1}/live/")
        observed = {row["id"] for row in json.loads(event)["elements"]}
        if any(set(dict(state.purchase_prices)) - observed for state in previous.values()):
            raise ValueError("Previous ownership has missing official outcomes")
    ratios, evidence = opponent_ratios(source, digest, historical_archives)
    pair = pair_projections(snapshot, recent_five(snapshot), ratios)
    cap = 1 + official["game_settings"]["max_extra_free_transfers"]
    decisions = plan_pair(pair, free_transfer_cap=cap, previous=previous)
    evidence["captains"] = {name: select_captains(decisions[name].weekly_lineups[0], pair[name], snapshot)
                            for name in POLICIES}
    evidence["free_transfer_cap"] = cap
    return _seal_round(path, registration, registration_digest, snapshot, evidence, decisions,
                       datetime.now(timezone.utc), predecessor=predecessor)
