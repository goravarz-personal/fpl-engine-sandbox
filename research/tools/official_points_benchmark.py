"""Replay archived official FPL ep_next and Recent Five on common resources."""

from dataclasses import replace
from datetime import datetime
import json
from math import isfinite

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.forecast import before_deadline
from fpl_engine.input_archive import read_input_archive
from fpl_engine.official import API
from fpl_engine.recommend import operational_forecasts, rules_from
from fpl_engine.transfers import draft_squad
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.dream_team_benchmark import PROFILE, budget_squad, expected, realized, unrestricted
from research.tools.goal_policy_comparison import cross_score
from research.tools.high_return_metrics import rank_metrics
from research.tools.joint_score_distribution import read_checked
from research.tools.joint_score_ownership import act, score

ARMS = ("recent_five", "official_ep_next")


def official_vectors(snapshot, receipt, baseline):
    """Bind the provider field to the archive's advertised next-event market."""
    body, evidence = receipt
    if evidence.source != API + "bootstrap-static/":
        raise ValueError("Unexpected external benchmark source")
    payload = evidence.read(body, snapshot.deadline)
    upcoming = [r for r in payload["events"] if r["is_next"] is True]
    if len(upcoming) != 1 or (upcoming[0]["id"], datetime.fromisoformat(
            upcoming[0]["deadline_time"])) != (snapshot.week, snapshot.deadline):
        raise ValueError("External benchmark does not advertise the snapshot target")
    raw = {r["id"]: r for r in payload["elements"]}
    players = {p.player_id: p for p in snapshot.players}
    if raw.keys() != players.keys() or len(raw) != len(payload["elements"]):
        raise ValueError("External benchmark player identity mismatch")
    values = {}
    for pid, entry in raw.items():
        player = players[pid]
        if (entry["team"], entry["now_cost"]) != (player.club, player.price_tenths):
            raise ValueError("External benchmark player market mismatch")
        value = entry.get("ep_next")
        if value is not None:
            if type(value) not in (str, int, float) or not isfinite(number := float(value)):
                raise ValueError("Invalid provider projected points")
            values[pid] = number
    projected = tuple(replace(row, weekly_points=(
        values.get(row.player.player_id) if row.weekly_points[0] is not None else None,
        *row.weekly_points[1:],
    )) for row in baseline)
    return projected, len(values)


def run():
    profile = json.loads(PROFILE.read_bytes())
    results, states = {}, {}
    previous = None
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, captures = read_input_archive(path, digest)
        if previous and (snapshot.season != previous.season or snapshot.week != previous.week + 1
                         or not before_deadline(previous.deadline, snapshot.players_captured_at)
                         or not before_deadline(previous.deadline, snapshot.fixtures_captured_at)):
            raise ValueError("Carried paths require consecutively refreshed markets")
        previous = snapshot
        bootstrap = json.loads(captures["raw_bootstrap"][0])
        rules = rules_from(profile, bootstrap)
        recent, *_ = operational_forecasts(snapshot, captures, bootstrap, rules, 3)
        external, field_count = official_vectors(snapshot, captures["raw_bootstrap"], recent)
        common = {row.player.player_id for row in external if row.weekly_points[0] is not None}
        recent = tuple(row if row.player.player_id in common else replace(
            row, weekly_points=(None, *row.weekly_points[1:])) for row in recent)
        if not states:
            initial = draft_squad(tuple(row for row in recent if row.player.player_id in common), 1000)
            states = dict.fromkeys(ARMS, initial)
        vectors = dict(zip(ARMS, (recent, external), strict=True))
        plans = {}
        for arm, rows in vectors.items():
            states[arm], action = act(snapshot, rows, states[arm], rules)
            plans[arm] = {"carried": action, "dream_xi": unrestricted(rows),
                          "dream_squad": budget_squad(rows, snapshot)}
        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        labels = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
        values = {arm: expected(rows) for arm, rows in vectors.items()}
        truth = {p: row.points for p, row in labels.players.items()}
        ranking = rank_metrics(values, truth, {p: row.position for p, row in labels.players.items()},
                               labels.minutes)
        common_checked = {p for p in truth if all(v.get(p) is not None for v in values.values())}
        for arm, row in plans.items():
            row["carried_realized"] = score(row["carried"], labels)
            row["dream_xi_realized"] = realized(row["dream_xi"], labels.players)
            row["dream_squad_realized"] = realized(row["dream_squad"], labels.players)
            row["carried_cross_score"] = {other: cross_score(row["carried"], pred)
                                          for other, pred in values.items()}
            top = sorted(common_checked, key=lambda pid: (-values[arm][pid], pid))[:20]
            row["top20_high_return"] = {t: {"hits": sum(truth[p] >= t for p in top),
                                            "available": sum(truth[p] >= t for p in common_checked)}
                                        for t in (7, 10, 15)}
        results[snapshot.week] = {
            "snapshot_sha256": digest,
            "official_field_receipt_sha256": captures["raw_bootstrap"][1].digest,
            "official_field_receipt_at": captures["raw_bootstrap"][1].available_at.isoformat(),
            "checked_outcome_sha256": checked["event"][1].digest,
            "official_field_count": field_count, "common_checked": len(common_checked),
            "ranking": ranking, "decisions": plans,
        }
    return {"classification": "Official archive field benchmark on observed targets; no independently sealed trial",
            "field_scope": "Provider ep_next as received; model internals and first publication unavailable",
            "origins": results}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
