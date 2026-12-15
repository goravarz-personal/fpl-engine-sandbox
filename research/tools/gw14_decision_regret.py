"""Replay only the admitted public hypothetical GW14 resources and policies."""

from dataclasses import asdict
import json
from pathlib import Path

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise
from fpl_engine.scoring import settle
from research.tools.appearance_checkpoint import GW14, SHA14
from research.tools.scoring_distribution import checked_receipts, forecasts


def run(*, audit_same_round_kickoff_revision=False):
    origin, prefix = read_input_archive(GW14, SHA14)
    ownership = json.loads(Path("examples/hypothetical-gw14-squad.json").read_bytes())
    rules = json.loads(Path("configs/official-2026-27.json").read_bytes())
    plan = advise(origin, prefix, ownership, rules)
    distributions = forecasts(origin, prefix)
    receipts = checked_receipts()
    outcomes = checked_fixture_outcomes(
        origin, receipts, audit_same_round_kickoff_revision=audit_same_round_kickoff_revision
    )
    scores = {}
    for label in ("hold", "immediate_free", "rolling_free"):
        row = plan["alternatives"][label]
        if row["status"] != "feasible":
            scores[label] = {"status": "infeasible"}
            continue
        xi, bench = tuple(row["xi"]), tuple(row["bench"])
        actual = outcomes.players
        if not set(xi) <= actual.keys():
            scores[label] = {"status": "incomplete_xi_labels",
                             "excluded": {pid: outcomes.excluded.get(pid)
                                          for pid in sorted(set(xi) - actual.keys())}}
            continue
        captain, vice = row["captain"], row["vice"]
        upside_captain, upside_vice = sorted(
            xi, key=lambda pid: (-distributions[pid]["recent_shrunk"]["points_7"], pid)
        )[:2]
        def realized_bonus(first, fallback):
            return actual[first].points if actual[first].appeared else (
                actual[fallback].points if actual[fallback].appeared else 0
            )

        bonus = realized_bonus(captain, vice)
        best_bonus = max((actual[p].points for p in xi if actual[p].appeared), default=0)
        details = {"proposed_net": row["expected_net"], "hits": row["hits"],
                   "incoming": row["incoming"], "outgoing": row["outgoing"], "captain": captain,
                   "captain_bonus": bonus, "captain_regret_on_same_xi": best_bonus - bonus,
                   "seven_plus_captain": upside_captain, "seven_plus_vice": upside_vice,
                   "seven_plus_captain_bonus": realized_bonus(upside_captain, upside_vice)}
        missing = set(xi + bench) - actual.keys()
        if missing:
            scores[label] = details | {"status": "incomplete_bench_labels",
                                       "excluded": {pid: outcomes.excluded.get(pid) for pid in sorted(missing)}}
            continue
        settled = settle(xi, bench, captain, vice, actual, hit_points=row["hits"])
        scores[label] = details | {"status": "scored", "scored": asdict(settled)}
    selected = scores[plan["recommendation"]]
    observed = [row["scored"]["points"] for row in scores.values() if row["status"] == "scored"]
    return {"audit_same_round_kickoff_revision": audit_same_round_kickoff_revision,
            "classification": "Archived public hypothetical research; policies generated retrospectively",
            "source_sha256": SHA14, "settlement_sha256": {k: e.digest for k, (_, e) in receipts.items()},
            "recommended": plan["recommendation"], "policies": scores,
            "recommendation_regret_vs_scored_choices": (
                max(observed) - selected["scored"]["points"] if len(observed) == len(scores) and selected["status"] == "scored" else None
            )}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-same-round-kickoff-revision", action="store_true")
    print(json.dumps(run(audit_same_round_kickoff_revision=parser.parse_args().audit_same_round_kickoff_revision),
                     sort_keys=True, separators=(",", ":")))
