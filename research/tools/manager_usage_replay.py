"""Fixed manager-continuity usage diagnostic on archived checked origins."""

from collections import defaultdict
from dataclasses import asdict
import json
from types import SimpleNamespace

from fpl_engine.appearance_audit import forecast_usage, score_usage
from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.minutes import counts, minutes_forecast
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked
from research.tools.opponent_components import context_coverage


def same_manager_observations(rows, match_reports, squads, club):
    selected = [r for r in match_reports if r.club == club]
    if not selected:
        return []
    latest = max(selected, key=lambda r: r.kickoff).manager
    same_manager = {r.fixture_id for r in selected if r.manager == latest}
    return [(row.starts, row.minutes) for row in rows
            if row.fixture_id in same_manager
            and squads.get(row.fixture_id, {}).get(row.player_id) == {club}][-5:]


def run_origin(path, digest, receipts):
    snapshot, source = read_input_archive(path, digest)
    players = {p.player_id: p for p in snapshot.players}
    labels = usage_labels(snapshot, source)
    forecasts = forecast_usage(snapshot, labels)
    squads, reports = {}, []
    bootstrap = json.loads(source["raw_bootstrap"][0])
    evidence = context_coverage(snapshot, bootstrap, team_reports=reports, match_squads=squads)
    positions, people = defaultdict(list), defaultdict(list)
    for row in labels:
        people[row.player_id].append(row)
        positions[players[row.player_id].position].append((row.starts, row.minutes))
    priors = {pos: counts(rows) for pos, rows in positions.items()}
    outcome = checked_fixture_outcomes(snapshot, receipts)
    matched, supported = [], []
    for row in json.loads(receipts["event"][0])["elements"]:
        pid = row["id"]
        starts = row["stats"].get("starts")
        if pid not in outcome.players or len(row["explain"]) != 1 or starts not in (0, 1):
            continue
        fid = row["explain"][0]["fixture"]
        if (pid, fid) not in forecasts:
            continue
        base = forecasts[pid, fid]["last_five_shrunk"]
        player = players[pid]
        manager_rows = same_manager_observations(people[pid], reports, squads, player.club)
        candidate = asdict(minutes_forecast(manager_rows, prior=priors[player.position], prior_weight=3)
                           ) if len(manager_rows) >= 3 else base
        actual = SimpleNamespace(starts=starts, minutes=outcome.minutes[pid])
        pair = ({"recent_five_usage": base, "named_same_manager": candidate}, actual)
        matched.append(pair)
        if len(manager_rows) >= 3:
            supported.append(pair)
    methods = ("recent_five_usage", "named_same_manager")
    return {"week": snapshot.week, "origin_sha256": digest, "context_sha256": evidence["archive_sha256"],
            "settlement_sha256": {k: e.digest for k, (_, e) in receipts.items()},
            "matched": score_usage(matched, methods), "supported": score_usage(supported, methods)}


def run():
    return {"classification": "Retrospective diagnostic; last observed manager carried forward, selection-conditioned",
            "origins": [run_origin(path, digest, read_checked(ROOT / f"gw{w}-checked-receipts.zip"))
                        for w, path, digest in ((13, GW13, SHA13), (14, GW14, SHA14))]}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
