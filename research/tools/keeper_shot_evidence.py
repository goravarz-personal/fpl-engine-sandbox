"""Audit team shot totals, goalkeeper labels and direct provider shot links."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from research.tools.ability_form_backtest import DIGESTS, load
from research.tools.position_event_forecasts import expected_floor
from research.tools.underlying_event_coverage import explicit_number

LONDON = ZoneInfo("Europe/London")
HASHES = {
    "E0-2526.csv": "3e3a8352f9ada6789c508d6ca184424421fed56a30400904a4a327c583407e62",
    "teams.csv": "b29df099cb0ad25413e284e53116099b0e0496874f99743dbc0870d8241b46c5",
    "fixtures.csv": "2d7e3950d346df14ca486cb09e9b9ba406d37d943775244eed06cdc021ffb3a9",
    "events-3754217.json": "f909d746de044db2d61de61c3e4585769bd7cf430b2c30cf4c3bf097a9c2aeee",
    "lineups-3754217.json": "f8e1da1befe392def2e2c3dbaf1b82e9ffea58c4701b4c2910de7ac28c3cfb73",
    "matches-2-27.json": "e07d6d360b30e0cd17f9aeea0db1502d2a5666d298f1b44b83a2d2f21ba3d21b",
}


def linked_shots(match, lineups, events):
    teams = {match["home_team"]["home_team_id"], match["away_team"]["away_team_id"]}
    rosters = {side["team_id"]: {p["player_id"] for p in side["lineup"]} for side in lineups}
    if set(rosters) != teams:
        raise ValueError("Match and lineup teams differ")
    indexed = {event["id"]: event for event in events}
    counts, links = Counter(), []
    for shot in events:
        if "shot" not in shot:
            continue
        counts["all_shots"] += 1
        outcome = shot["shot"]["outcome"]["name"]
        if outcome not in {"Goal", "Saved", "Saved to Post"}:
            continue
        counts["on_target_shot_outcomes"] += 1
        shooter_team = shot["team"]["id"]
        if shot["player"]["id"] not in rosters.get(shooter_team, ()):
            continue
        candidates = []
        for other in shot.get("related_events", ()):
            action = indexed[other]
            if (action["type"]["name"] != "Goal Keeper" or shot["id"] not in action.get("related_events", ())
                    or action["team"]["id"] == shooter_team or action["period"] != shot["period"]):
                continue
            keeper = action["player"]["id"]
            expected_type = "Goal Conceded" if outcome == "Goal" else "Shot Saved"
            if (keeper in rosters.get(action["team"]["id"], ())
                    and action["goalkeeper"]["type"]["name"] == expected_type):
                candidates.append(action)
        if len(candidates) == 1:
            action, = candidates
            links.append({"shot": shot["id"], "goalkeeper_event": action["id"],
                          "goalkeeper": action["player"]["id"], "outcome": outcome,
                          "minute": shot["minute"], "period": shot["period"]})
    return dict(counts), links


def modern_evidence(root, player_file, *, fixture_digests=None, player_digest=None, shot_name="E0-2526.csv"):
    fixture_digests = HASHES if fixture_digests is None else fixture_digests
    player_digest = DIGESTS["2025-26"] if player_digest is None else player_digest
    teams = {int(row["id"]): row["name"] for row in load(root / "teams.csv", fixture_digests["teams.csv"])}
    aliases = {"Man Utd": "Man United", "Sheffield Utd": "Sheffield United", "Spurs": "Tottenham"}
    fixtures = load(root / "fixtures.csv", fixture_digests["fixtures.csv"])
    stats = load(root / shot_name, fixture_digests[shot_name])
    by_fixture = {(row["HomeTeam"], row["AwayTeam"], row["Date"], row["Time"]): row for row in stats}
    if len(by_fixture) != len(stats):
        raise ValueError("Ambiguous team shot fixture")
    joined, rejected = {}, Counter()
    for r in fixtures:
        if r["finished"] != "True":
            continue
        home, away = int(r["team_h"]), int(r["team_a"])
        kickoff = datetime.fromisoformat(r["kickoff_time"]).astimezone(LONDON)
        home_name, away_name = (aliases.get(teams[club], teams[club]) for club in (home, away))
        row = by_fixture.get((home_name, away_name, kickoff.strftime("%d/%m/%Y"), kickoff.strftime("%H:%M")))
        if not row or (row["FTHG"], row["FTAG"]) != (r["team_h_score"], r["team_a_score"]):
            rejected["fixture_time_or_score_mismatch"] += 1
            continue
        if any(not row[key].isdigit() for key in ("HS", "AS", "HST", "AST")):
            rejected["missing_team_statistics"] += 1
            continue
        joined[int(r["id"])] = home, away, datetime.fromisoformat(r["kickoff_time"]), row

    observations = []
    coverage = Counter()
    joined_player_fixtures = set()
    for r in load(player_file, player_digest):
        if r["position"] != "GK" or r["minutes"] != "90" or r["starts"] != "1":
            continue
        f = joined.get(int(r["fixture"]))
        if f is None:
            continue
        home, away, kickoff, row = f
        if r["was_home"] not in {"True", "False"}:
            rejected["keeper_unknown_venue"] += 1
            continue
        venue = r["was_home"] == "True"
        club, opponent = (home, away) if venue else (away, home)
        if (datetime.fromisoformat(r["kickoff_time"]) != kickoff or int(r["opponent_team"]) != opponent
                or r["team"] != teams[club]):
            rejected["keeper_identity_mismatch"] += 1
            continue
        on_target = int(row["AST" if venue else "HST"])
        saves = int(r["saves"])
        if saves > on_target:
            rejected["saves_exceed_team_shots_on_target"] += 1
            continue
        identity = int(r["element"]), int(r["fixture"])
        if identity in joined_player_fixtures:
            raise ValueError("Duplicate goalkeeper fixture")
        joined_player_fixtures.add(identity)
        coverage["expected_goals_conceded"] += explicit_number(r.get("expected_goals_conceded")) is not None
        coverage["conceded_matches_team_score"] += r["goals_conceded"] == row["FTAG" if venue else "FTHG"]
        observations.append((kickoff, identity[0], opponent, not venue, on_target, saves))

    errors = defaultdict(list)
    selection_rows = 0
    observations.sort()
    for kickoff, player, opponent, opponent_home, _, actual in observations:
        # Completed-match evidence with a retrospective cutoff, not an archived deadline.
        older = [r for r in observations if r[0] + timedelta(hours=4) < kickoff - timedelta(days=1)]
        history = [row for row in older if row[1] == player][-8:]
        league = [row[4] for row in older if row[3] == opponent_home]
        opposing = [row[4] for row in older if row[2:4] == (opponent, opponent_home)]
        faced = sum(row[4] for row in history)
        if len(history) < 3 or not league or not opposing or faced == 0:
            continue
        baseline = mean(row[5] for row in history)
        league_mean = mean(league)
        expected_on_target = (sum(opposing) + 5 * league_mean) / (len(opposing) + 5)
        opponent_adjusted = baseline * expected_on_target / league_mean
        for name, estimate in (("recent_keeper_saves", baseline), ("opponent_adjusted_saves", opponent_adjusted)):
            errors[name].append((estimate - actual, expected_floor(estimate, 3) - actual // 3))
        selection_rows += 1
    return {"matched_fixtures": len(joined), "source_team_matches": len(stats), "rejected": dict(rejected),
            "keeper_full_match_rows": len(observations), "keeper_field_coverage": dict(coverage),
            "conditional_save_evaluation_rows": selection_rows,
            "metrics": {key: {"saves_mae": mean(abs(x) for x, _ in pairs),
                              "save_points_mae": mean(abs(x) for _, x in pairs)}
                        for key, pairs in errors.items()}}


def run(root, player_file):
    raw = {}
    for key in ("events-3754217.json", "matches-2-27.json", "lineups-3754217.json"):
        data = (root / key).read_bytes()
        if sha256(data).hexdigest() != HASHES[key]:
            raise ValueError(f"Unexpected StatsBomb digest for {key}")
        raw[key] = json.loads(data)
    match, = [m for m in raw["matches-2-27.json"] if m["match_id"] == 3754217]
    counts, links = linked_shots(match, raw["lineups-3754217.json"], raw["events-3754217.json"])
    return {"classification": "Exploratory completed-match sources; no independently eligible forecast outcomes",
            "source_sha256": HASHES, "modern_team_shots": modern_evidence(root, player_file),
            "statsbomb_direct_shots": {"fixture": match["match_id"], "date": match["match_date"],
                                       "counts": counts, "links": links}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("fpl_player_csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.sources, args.fpl_player_csv), indent=2, sort_keys=True))
