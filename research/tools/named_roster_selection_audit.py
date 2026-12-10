"""Measure how checked named-squad coverage differs from the archived market."""

from collections import defaultdict
import json
from statistics import mean

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.commentary_point_scores import load_named
from research.tools.joint_score_distribution import read_checked


def population(rows):
    return {"n": len(rows), "nonappearances": sum(not row.appeared for row in rows),
            "mean_points": mean(row.points for row in rows) if rows else None,
            "seven_plus": sum(row.points >= 7 for row in rows)}


def comparison(market, named, outcomes):
    common = market.keys() & outcomes.keys()
    groups = defaultdict(set)
    for pid in common:
        groups[market[pid]].add(pid)
        groups["all"].add(pid)
    return {
        "buyable_players": len(market),
        "checked_buyable_players": len(common),
        "checked_named_buyable_players": len(common & named),
        "within_checked_market": {
            group: {
                "named": population([outcomes[p] for p in sorted(players & named)]),
                "not_named_in_reconciled_sample": population([outcomes[p] for p in sorted(players - named)]),
            } for group, players in sorted(groups.items())
        },
    }


def run():
    named, _, source, _ = load_named()
    result = {}
    for path, digest in ((GW13, SHA13), (GW14, SHA14)):
        snapshot, _ = read_input_archive(path, digest)
        checked = read_checked(ROOT / f"gw{snapshot.week}-checked-receipts.zip")
        settled = checked_fixture_outcomes(snapshot, checked, audit_same_round_kickoff_revision=True)
        market = {p.player_id: p.position for p in snapshot.players if p.buyable}
        selected = {row["player"] for row in named if row["week"] == snapshot.week}
        result[snapshot.week] = comparison(market, selected, settled.players) | {
            "deadline_market_sha256": digest, "checked_outcome_sha256": checked["event"][1].digest,
            "named_source_evidence": source[snapshot.week],
        }
    return {"classification": "Post-settlement named-squad selection coverage audit; no forecast",
            "origins": result}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
