"""Bind retrospective nomination outcomes to dated official market membership."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from zoneinfo import ZoneInfo

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked
from research.tools.market_availability import fit_nomination
from research.tools.player_commentary_evidence import ARCHIVES, GROUPS, captures


def full_sheet(lineup):
    names = {str(r["id"]): r["position"] for r in lineup["players"]}
    starters = {str(p) for row in lineup["formation"]["lineup"] for p in row}
    bench = {p for p, role in names.items() if role == "Substitute"}
    if (len(names) != 20 or len(lineup["players"]) != 20 or len(starters) != 11
            or starters != names.keys() - bench):
        return None
    return set(names), starters


def bind_results(snapshot, raw, checked):
    labels = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
    official = {r["id"]: r for r in raw["elements"]}
    market = defaultdict(list)
    for player in snapshot.players:
        if player.buyable:
            market[player.club].append((player.player_id, str(official[player.player_id]["code"])))
    team_code = {r["id"]: str(r["code"]) for r in raw["teams"]}
    frozen = {f.fixture_id: f for f in snapshot.fixtures if f.week == snapshot.week}
    fixtures = {r["id"]: r for r in json.loads(checked["fixtures"][0]) if r["event"] == snapshot.week}
    counts = Counter(club for f in frozen.values() for club in (f.home, f.away))
    seen, excluded = [], Counter()
    for fid, provider, context, received in captures(snapshot.week):
        f = frozen.get(int(fid))
        actual = fixtures.get(int(fid))
        match = context["match"]
        kickoff = datetime.fromisoformat(match["kickoff"]).replace(tzinfo=ZoneInfo(match["kickoffTimezoneString"]))
        if (f is None or actual is None or actual["finished"] is not True or int(match["matchId"]) != provider
                or (actual["team_h"], actual["team_a"]) != (f.home, f.away)
                or datetime.fromisoformat(actual["kickoff_time"]) != kickoff
                or not before_deadline(snapshot.players_captured_at, kickoff)
                or not before_deadline(kickoff, received)):
            raise ValueError("Nomination fixture lineage disagrees with checked market")
        for side, club in (("home", f.home), ("away", f.away)):
            lineup = context["lineups"][f"{side}_team"]
            if str(lineup["teamId"]) != team_code[club]:
                raise ValueError("Nomination team lineage disagrees with market")
            sheet = full_sheet(lineup)
            if sheet is None or counts[club] != 1:
                excluded["incomplete_or_compound_sides"] += 1
                continue
            named, starters = sheet
            for pid, provider_id in market[club]:
                if pid not in labels.minutes:
                    excluded["missing_minutes"] += 1
                    continue
                nominated, started = provider_id in named, provider_id in starters
                minutes = labels.minutes[pid]
                if (not nominated and minutes) or (started and not minutes):
                    excluded["sheet_minutes_disagree"] += 1
                    continue
                seen.append({"player": pid, "fixture": int(fid), "complete_sheet": True,
                             "registration_verified": True, "registered_at": snapshot.players_captured_at,
                             "kickoff": kickoff, "available_at": max(received, *(e.available_at for _, e in checked.values())),
                             "nominated": nominated, "started": int(started), "minutes": minutes})
    return seen, excluded


def run():
    historical, origins = [], {}
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, source = read_input_archive(path, digest)
        # Never fit across individuals as if their repeated observations shared identity.
        by_player = defaultdict(list)
        for row in historical:
            by_player[row["player"]].append(row)
        supported = sum(fit_nomination(rows, snapshot.deadline) is not None for rows in by_player.values())
        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        rows, excluded = bind_results(snapshot, json.loads(source["raw_bootstrap"][0]), checked)
        historical.extend(rows)
        origins[snapshot.week] = {
            "market_sha256": digest, "lineup_sha256": ARCHIVES[GROUPS[snapshot.week]],
            "checked_outcome_sha256": checked["event"][1].digest,
            "prior_players_with_eligible_nomination_fit": supported,
            "verified_market_nominations": sum(r["nominated"] for r in rows),
            "verified_market_omissions": sum(not r["nominated"] for r in rows),
            "latest_label_available_at": max((r["available_at"].isoformat() for r in rows), default=None),
            "excluded": dict(excluded),
        }
    return {"classification": "Postdeadline label and historical fit-readiness audit; no market nomination predictions",
            "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
