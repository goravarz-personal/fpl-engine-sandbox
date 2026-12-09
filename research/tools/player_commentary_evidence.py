"""Verify official match commentary as scoped evidence of player-level attempts."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from fpl_engine.forecast import before_deadline
from fpl_engine.live import NoRedirect
from fpl_engine.providers import LEAGUE, fetch_json
from research.tools.historical_context_readiness import load_index
from research.tools.official_team_shots import ARCHIVES, ROOT, run as shot_receipts

GROUPS = {week: "gw3-gw7-received-2026-12-08" for week in range(3, 8)} | {8: "gw8-received-2026-12-08", 9: "gw9-gw11", 10: "gw9-gw11",
          11: "gw9-gw11", 12: "gw12-batch",
          13: "gw13-received-2026-12-08", 14: "gw14-received-2026-12-08"}
TEAM_SHOT_BATCHES = dict.fromkeys(range(3, 8), "gw3-7") | {8: "gw8", 9: "gw9-12", 10: "gw9-12", 11: "gw9-12",
                     12: "gw9-12", 13: "gw13-14", 14: "gw13-14"}
MANIFESTS = {week: ROOT / f"research/sources/official-player-commentary-gw{week}-receipts.json"
             for week in GROUPS}
MANIFEST = MANIFESTS[14]
ATTEMPTS = {"attempt saved", "attempt blocked", "miss", "post", "goal", "penalty goal"}
ONTARGET = {"attempt saved", "goal", "penalty goal"}


def endpoint(code, cursor, limit=100):
    if limit not in (50, 100):
        raise ValueError("Unsupported commentary page size")
    params = {"lang": "en", "_limit": limit}
    if cursor is not None:
        params["_next"] = cursor
    return f"{LEAGUE}v2/matches/{code}/commentary?{urlencode(params)}"


def verify_pages(code, pages, kickoff, deadline=None):
    cursor, seen_cursors = None, set()
    rows, times = [], []
    limit = pages[0][1].get("limit", 100) if pages else 100
    for payload, receipt in pages:
        if receipt.get("limit", 100) != limit:
            raise ValueError("Commentary pagination changed page size")
        if receipt["source"] != endpoint(code, cursor, limit) or sha256(payload).hexdigest() != receipt["sha256"]:
            raise ValueError("Commentary receipt digest or endpoint disagrees")
        available = datetime.fromisoformat(receipt["received_at"])
        if not before_deadline(kickoff, available) or (times and available < times[-1]):
            raise ValueError("Commentary receipt does not follow the completed fixture in order")
        times.append(available)
        if deadline is not None and not before_deadline(available, deadline):
            raise ValueError("Commentary receipt did not predate deadline")
        page = json.loads(payload)
        if not isinstance(page["data"], list) or not page["data"]:
            raise ValueError("Expected nonempty commentary page")
        rows.extend(page["data"])
        cursor = page["pagination"]["_next"]
        if cursor in seen_cursors:
            raise ValueError("Duplicate commentary cursor")
        seen_cursors.add(cursor)
    if not times or cursor is not None:
        raise ValueError("Incomplete commentary pagination")
    serialized = {json.dumps(row, sort_keys=True) for row in rows}
    if len(serialized) != len(rows):
        raise ValueError("Duplicate commentary rows")
    return rows, max(times)


def roster_from(lineups):
    roster, keepers = {}, defaultdict(list)
    for side in ("home_team", "away_team"):
        team = lineups[side]
        club = str(team["teamId"])
        for row in team["players"]:
            pid = str(row["id"])
            if pid in roster:
                raise ValueError("Duplicate player in named match squads")
            roster[pid] = club
            if "Goalkeeper" in (row["position"], row.get("subPosition")):
                names = {row["firstName"] + " " + row["lastName"], row.get("knownName")}
                keepers[club].append((pid, {name for name in names if name}))
    return roster, keepers


def summarize(rows, lineups, match, kickoff, received, team_totals):
    roster, keepers = roster_from(lineups)
    clubs = {str(match[f"{side}Team"]["id"]): (side, match[f"{side}Team"]["name"]) for side in ("home", "away")}
    if set(roster.values()) != clubs.keys():
        raise ValueError("Commentary lineup teams disagree with official fixture")
    final = [row for row in rows if row["type"] == "end 14"]
    expected_score = "Match ends, " + ", ".join(
        f"{match[f'{side}Team']['name']} {match[f'{side}Team']['score']}" for side in ("home", "away")
    ) + "."
    if len(final) != 1 or final[0]["comment"] != expected_score:
        raise ValueError("Commentary final score differs from official full-time result")
    type_counts, rejected = Counter(), Counter()
    shots, credited_assists, direct_pairs = defaultdict(Counter), Counter(), []
    set_piece_evidence = []
    last = None
    for row in rows:
        wall = datetime.fromisoformat(row["timestamp"])
        if wall.tzinfo is not None:
            raise ValueError("Unexpected nonlocal commentary clock")
        when = wall.replace(tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
        if last and when < last:
            raise ValueError("Commentary match events are out of order")
        last = when
        category = row["type"]
        type_counts[category] += 1
        if category not in ATTEMPTS:
            continue
        prose = row["comment"]
        if not kickoff <= when < min(received, kickoff + timedelta(hours=4)):
            rejected["attempt_outside_completed_match"] += 1
            continue
        if category == "goal" and "own goal" in prose.lower():
            rejected["own_goal_not_shot"] += 1
            continue
        pid, club = str(row.get("player1")), str(row.get("team1"))
        if roster.get(pid) != club:
            rejected["unverified_shooter_club"] += 1
            continue
        shots[pid]["attempts"] += 1
        shots[pid]["on_target"] += category in ONTARGET
        if category == "penalty goal":
            set_piece_evidence.append({"actor": pid, "role": "penalty_scorer", "time": when.isoformat()})
        if "direct free kick" in prose.lower():
            set_piece_evidence.append({"actor": pid, "role": "described_direct_free_kick_shooter",
                                       "time": when.isoformat()})
        if "Assisted by " in prose:
            assister = str(row.get("player2"))
            if assister != pid and roster.get(assister) == club:
                credited_assists[assister] += 1
                if any(text in prose.lower() for text in ("following a corner", "following a set piece situation")):
                    set_piece_evidence.append({"actor": assister, "role": "described_creator_after_set_piece",
                                               "time": when.isoformat()})
            else:
                rejected["unverified_chance_creator"] += 1
        if category == "attempt saved":
            other, = clubs.keys() - {club}
            name = clubs[other][1]
            matches = {keeper for keeper, variants in keepers[other]
                       if any(f" by {variant} ({name})" in prose for variant in variants)}
            if len(matches) == 1:
                goalkeeper, = matches
                direct_pairs.append({"shooter": pid, "keeper": goalkeeper, "event_time": when.isoformat()})
            elif matches:
                rejected["ambiguous_text_keeper_link"] += 1
    by_side = {}
    for club, (side, _) in clubs.items():
        observed = {key: sum(values[key] for pid, values in shots.items() if roster[pid] == club)
                    for key in ("attempts", "on_target")}
        expected = {key: team_totals[side].get(field)
                    for key, field in (("attempts", "shots"), ("on_target", "shots_on_target"))}
        by_side[side] = {"commentary": observed, "official_team_statistics": expected,
                          "attempts_reconciled": observed["attempts"] == expected["attempts"],
                          "on_target_reconciled": observed["on_target"] == expected["on_target"]}
    return {"type_counts": type_counts, "rejected": rejected, "teams": by_side,
            "provider_player_attempts": shots, "provider_chance_creators": credited_assists,
            "text_verified_shooter_keeper_pairs": direct_pairs, "named_set_piece_context": set_piece_evidence}


def captures(week):
    group = GROUPS[week]
    path = ROOT / "experiments/context" / group / "captures.zip"
    if sha256(path.read_bytes()).hexdigest() != ARCHIVES[group]:
        raise ValueError("Original structured fixture identity archive changed")
    snapshot, _ = load_index()
    expected_fixtures = {str(f.fixture_id) for f in snapshot.fixtures if f.week == week}
    with ZipFile(path) as bundle:
        for member in sorted(n for n in bundle.namelist() if n.endswith("/evidence.json")):
            evidence = json.loads(bundle.read(member))
            fixture = str(evidence["mapping"]["fixture_id"])
            if fixture not in expected_fixtures:
                continue
            code = evidence["mapping"]["provider_match_code"]
            data = {}
            for key in ("match", "lineups"):
                receipt = evidence["receipts"][key]
                expected = f"{LEAGUE}v2/matches/{code}" if key == "match" else f"{LEAGUE}v3/matches/{code}/lineups"
                raw = bundle.read(member.removesuffix("evidence.json") + f"{key}.json")
                if receipt["source"] != expected or sha256(raw).hexdigest() != receipt["sha256"]:
                    raise ValueError("Bound match receipt changed")
                data[key] = json.loads(raw)
            yield fixture, code, data, datetime.fromisoformat(evidence["available_at"])


def collect(cache, week=14, limit=100):
    cache.mkdir(parents=True, exist_ok=True)
    client = build_opener(NoRedirect())
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=4)
    manifest = {}
    checkpoint = cache / "receipts.partial.json"
    for fixture, code, _, _ in captures(week):
        manifest[fixture] = []
        cursor = None
        for number in range(8):
            body, rec = fetch_json(client, endpoint(code, cursor, limit), cutoff)
            file = f"{fixture}-{number}.json"
            with (cache / file).open("xb") as out:
                out.write(body)
            manifest[fixture].append(rec | {"file": file, "limit": limit})
            checkpoint.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
            cursor = json.loads(body)["pagination"]["_next"]
            if cursor is None:
                break
        else:
            raise ValueError("Commentary pagination exceeded pilot bound")
    if not manifest:
        raise ValueError("No checked fixture identities for commentary collection")
    checkpoint.replace(cache / "receipts.json")


def run(cache, manifest=None, *, deadline=None, week=14):
    manifest = MANIFESTS[week] if manifest is None else manifest
    indexed = json.loads(manifest.read_bytes())
    bound = list(captures(week))
    if indexed.keys() != {fixture for fixture, *_ in bound}:
        raise ValueError("Commentary manifest does not match the requested fixture group")
    totals = shot_receipts(batch=TEAM_SHOT_BATCHES[week])["fixtures"]
    snapshot, bootstrap = load_index()
    calendar = {str(row.fixture_id): row for row in snapshot.fixtures}
    teams = {row["id"]: str(row["code"]) for row in bootstrap["teams"]}
    fpl_ids = defaultdict(set)
    for player in bootstrap["elements"]:
        fpl_ids[str(player["code"])].add(player["id"])
    result, rejected = {}, {}
    for fixture, code, payload, context_available in bound:
        match = payload["match"]
        actual = calendar[fixture]
        kickoff = datetime.fromisoformat(match["kickoff"]).replace(tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
        if (int(match["matchId"]) != code or match["period"] != "FullTime"
                or actual.kickoff_at != kickoff or actual.finished is not True
                or (str(match["homeTeam"]["id"]), str(match["awayTeam"]["id"])) != (teams[actual.home], teams[actual.away])):
            raise ValueError("Commentary match is not the same checked league fixture")
        pages = [((cache / item["file"]).read_bytes(), item) for item in indexed[fixture]]
        try:
            rows, received = verify_pages(code, pages, kickoff, deadline)
            shots_available = datetime.fromisoformat(totals[fixture]["available_at"])
            if deadline is not None and not all(before_deadline(value, deadline) for value in (context_available, shots_available)):
                raise ValueError("Matching lineup or team-statistics receipt did not predate deadline")
            data = summarize(rows, payload["lineups"], match, kickoff, received, totals[fixture]["teams"])
        except ValueError as exc:
            rejected[fixture] = str(exc)
            continue
        names = set(data["provider_player_attempts"]) | set(data["provider_chance_creators"])
        names.update(pid for pair in data["text_verified_shooter_keeper_pairs"] for pid in (pair["shooter"], pair["keeper"]))
        names.update(item["actor"] for item in data["named_set_piece_context"])
        ids = {pid: next(iter(fpl_ids[pid])) for pid in sorted(names) if len(fpl_ids[pid]) == 1}
        result[fixture] = {"received_at": received.isoformat(), "provider_match": code, "fpl_id_crosswalk": ids,
                           "available_at": max(received, context_available, shots_available).isoformat(), **data}
    return {"classification": "Official commentary coverage only, shots reconciled separately; no xG or set-piece taker inference",
            "deadline": deadline.isoformat() if deadline else None,
            "fixture_context_sha256": ARCHIVES[GROUPS[week]], "commentary_manifest_sha256": sha256(manifest.read_bytes()).hexdigest(),
            "fixtures": result, "rejected": rejected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--week", type=int, choices=GROUPS, default=14)
    parser.add_argument("--deadline", type=datetime.fromisoformat)
    parser.add_argument("--page-size", type=int, choices=(50, 100), default=100)
    args = parser.parse_args()
    if args.collect:
        collect(args.cache, args.week, args.page_size)
    else:
        print(json.dumps(run(args.cache, args.manifest, deadline=args.deadline, week=args.week), sort_keys=True, separators=(",", ":")))
