"""Archived, fixture-level calibration for selection and scoring tail rates."""

from collections import defaultdict
from datetime import datetime
import json
from math import log
from statistics import mean
from zipfile import ZipFile

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.snapshots import CaptureEvidence
from fpl_engine.usage_inputs import usage_labels
from research.tools.appearance_checkpoint import GW14, SHA14, ROOT

THRESHOLDS = (5, 7, 10, 15)


def indicators(minutes, points, stats):
    result = {"positive_minutes": minutes > 0, "sixty_minutes": minutes >= 60}
    result.update({f"points_{n}": points >= n for n in THRESHOLDS})
    if type(stats.get("clean_sheets")) is int:
        result["clean_sheet_credit"] = stats["clean_sheets"] > 0
    if all(type(stats.get(field)) is int for field in ("goals_scored", "assists")):
        result["attacking_return"] = stats["goals_scored"] + stats["assists"] > 0
    return result


def probability(position, recent):
    """Shrink five player fixtures by three position observations."""
    base = {key: mean(row[key] for row in position if key in row)
            for key in set().union(*position)}
    updated = {}
    for key, rate in base.items():
        player = [row[key] for row in recent if key in row]
        updated[key] = (sum(player) + 3 * rate) / (len(player) + 3)
    return {"position": base, "recent_shrunk": updated}


def forecasts(snapshot, receipts):
    labels = usage_labels(snapshot, receipts)
    data = {}
    for name, (body, _) in receipts.items():
        if name.startswith("raw_event_"):
            for row in json.loads(body)["elements"]:
                if len(row["explain"]) == 1:
                    data[row["id"], row["explain"][0]["fixture"]] = row["stats"]
    market = {p.player_id: p for p in snapshot.players}
    by_role, by_player = defaultdict(list), defaultdict(list)
    for label in labels:
        stats = data.get((label.player_id, label.fixture_id), {})
        event = indicators(label.minutes, label.points, stats)
        by_role[market[label.player_id].position].append(event)
        by_player[label.player_id].append(event)
    return {pid: probability(by_role[player.position], by_player[pid][-5:])
            for pid, player in market.items() if by_role[player.position]}


def evaluate(predicted, snapshot, receipts):
    actual = checked_fixture_outcomes(snapshot, receipts)
    paired = {}
    for row in json.loads(receipts["event"][0])["elements"]:
        pid = row["id"]
        if pid not in predicted or pid not in actual.players or len(row["explain"]) != 1:
            continue
        paired[pid] = indicators(actual.minutes[pid], actual.players[pid].points, row["stats"])
    result = {}
    for name in ("position", "recent_shrunk"):
        breakdown = {}
        for field in sorted(set().union(*paired.values())):
            rows = [(predicted[pid][name][field], row[field], pid) for pid, row in paired.items()
                    if field in row and field in predicted[pid][name]]
            if not rows:
                continue
            bins = defaultdict(list)
            for prob, label, _ in rows:
                bins[min(int(prob * 5), 4)].append((prob, label))
            breakdown[field] = {"n": len(rows), "brier": mean((p - y) ** 2 for p, y, _ in rows),
                                "log_loss": mean(-log(max(1e-15, p if y else 1-p)) for p, y, _ in rows),
                                "top_20_hits": sum(y for _, y, _ in sorted(rows, key=lambda r: (-r[0], r[2]))[:20]),
                                "calibration": [{"bin": k, "n": len(v),
                                                 "mean_probability": mean(p for p, _ in v),
                                                 "observed": mean(y for _, y in v)}
                                                for k, v in sorted(bins.items())]}
        result[name] = breakdown
    return result


def checked_receipts():
    with ZipFile(ROOT / "gw14-checked-receipts.zip") as archive:
        metadata = json.loads(archive.read("settlement.json"))["sources"]
        receipts = {}
        for name, row in metadata.items():
            for field in ("captured_at", "available_at"):
                row[field] = datetime.fromisoformat(row[field])
            receipts[name] = archive.read(f"{name}.json"), CaptureEvidence(**row)
    return receipts


def run():
    snapshot, captures = read_input_archive(GW14, SHA14)
    predicted = forecasts(snapshot, captures)
    receipts = checked_receipts()
    return {"classification": "Retrospective single-fixture calibration, no independent seal",
            "origin_sha256": SHA14, "settlement_sha256": {k: v.digest for k, (_, v) in receipts.items()},
            "metrics": evaluate(predicted, snapshot, receipts)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
