"""Project fixed-origin season decisions on identical starting resources."""

import argparse
import json
from pathlib import Path

from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState, SeasonRules
from fpl_engine.forecast import forecast
from fpl_engine.planning import season_rollout
from fpl_engine.settlement import archived_snapshot
from fpl_engine.transfers import SquadState


def preview(artifact, profile, horizon, prior):
    recommendation, digest, snapshot = archived_snapshot(artifact)
    rules = SeasonRules(
        profile["season"], profile["source"], profile["final_week"], profile["free_transfer_cap"],
        profile["hit_cost"], ChipRules(
            tuple(Allowance(Chip(row["chip"]), row["first_week"], row["last_week"], row["count"])
                  for row in profile["chips"]["allowances"]),
            profile["chips"]["preserve_saved_transfers"], profile["chips"]["free_hit_min_gap"],
        ),
    )
    if rules.season != snapshot.season:
        raise ValueError("Season profile does not match the frozen capture")
    estimates = forecast(
        start_week=snapshot.week, deadline=snapshot.deadline, players_captured_at=snapshot.players_captured_at,
        fixtures_captured_at=snapshot.fixtures_captured_at, players=snapshot.players,
        fixtures=snapshot.fixtures, covered_weeks=snapshot.covered_weeks, history=snapshot.history,
        final_week=rules.final_week, forecast_weeks=rules.final_week - snapshot.week + 1,
        prior_fixtures=prior,
    )
    prices = {player.player_id: player.price_tenths for player in snapshot.players}
    squad = tuple((player, prices[player]) for player in recommendation["starters"] + recommendation["bench"])
    initial = SquadState(squad, 1000 - sum(price for _, price in squad), 1)
    settings = {"start_week": snapshot.week, "horizon": horizon, "rules": rules,
                "inventory": ChipState(), "beam_width": 2}
    return {
        "classification": "Fixed-origin hypothetical projection; no realized gameweeks used",
        "forecast_sha256": digest, "prior_fixtures": prior, "horizon": horizon,
        "initial_resources": {"squad": squad, "bank_tenths": initial.bank_tenths,
                              "free_transfers": initial.free_transfers, "played_chips": []},
        "limitations": [
            "Future market prices, state of fixtures and forecast rates are frozen at origin.",
            "Captain bonus uses a maximum projected points proxy; no autosubs or vice fallback in projections.",
            "Chip allocation uses projected fixed-origin uplifts, with eligibility rechecked on the rolled state.",
        ],
        "active": season_rollout(estimates, initial, **settings),
        "hold": season_rollout(estimates, initial, **settings, max_transfers=0),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--horizon", type=int, default=1)
    parser.add_argument("--prior", type=float, default=3)
    args = parser.parse_args()
    print(json.dumps(preview(args.artifact, json.loads(args.profile.read_bytes()), args.horizon, args.prior),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
