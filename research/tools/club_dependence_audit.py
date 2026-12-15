"""Fixed comparison of empirical Monte Carlo dependence on checked archives."""

import json
from statistics import mean

from fpl_engine.fixture_outcomes import checked_fixture_outcomes
from fpl_engine.input_archive import read_input_archive
from fpl_engine.simulation import compare_point_distributions, simulate_gameweek
from research.tools.appearance_checkpoint import GW13, GW14, ROOT, SHA13, SHA14
from research.tools.joint_score_distribution import read_checked

DRAWS = 256
SEED = 42
SHARED = 0.5


def compare(origin, receipts, *, draws=DRAWS, seed=SEED):
    # Choose simulations before inspecting checked targets. Settlement excludes
    # player or fixture identity revisions under the unchanged strict gate.
    independent = simulate_gameweek(origin, draws=draws, seed=seed)
    club_rank = simulate_gameweek(origin, draws=draws, seed=seed, shared_club_rank=SHARED)
    outcomes = checked_fixture_outcomes(origin, receipts)
    cohort = sorted(outcomes.players.keys() & independent[0][1].keys())
    if not cohort:
        raise ValueError("No matched checked player points for the dependence audit")

    def point_draws(scenarios):
        return [[outcomes[pid].points for pid in cohort] for _, outcomes in scenarios]

    observed = [outcomes.players[pid].points for pid in cohort]
    return compare_point_distributions(point_draws(club_rank), point_draws(independent), observed)


def run():
    origins = []
    for week, archive, digest in ((13, GW13, SHA13), (14, GW14, SHA14)):
        origin, _ = read_input_archive(archive, digest)
        receipts = read_checked(ROOT / f"gw{week}-checked-receipts.zip")
        origins.append({"week": week, "archive_sha256": digest,
                        "checked_event_sha256": receipts["event"][1].digest,
                        **compare(origin, receipts)})
    return {"classification": "Fixed retrospective Monte Carlo diagnostic, no independent seal",
            "draws": DRAWS, "seed": SEED, "shared_club_rank": SHARED,
            "mean_delta_crps": mean(r["delta_mean_crps"] for r in origins),
            "origins": origins}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
