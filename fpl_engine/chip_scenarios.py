"""Synthetic joint chip and transfer opportunity-cost scenarios."""

import json

from fpl_engine.chips import Allowance, Chip, ChipRules, ChipState, chip_options
from fpl_engine.forecast import Forecast, Player
from fpl_engine.transfers import SquadState

SCENARIOS = {
    "later_double": ((3, 4), (3, 10), (3, 3)),
    "later_blank": ((3, 4), (3, 0), (2, 3)),
    "later_rotation": ((3, 4), (1, 1), (2, 2)),
}


def compare():
    positions = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
    players = [Player(i + 1, i // 3 + 1, role, 50) for i, role in enumerate(positions)]
    players.append(Player(16, 6, "MID", 50))
    initial = SquadState(tuple((p.player_id, 50) for p in players[:-1]), 250, 0)
    results = []
    for scenario, periods in SCENARIOS.items():
        for chip in Chip:
            rules = ChipRules((Allowance(chip, 2, 4),), True)
            for policy, use in (("now", 2), ("defer", 3), ("never", None)):
                state, inventory = initial, ChipState()
                total = 0
                weeks = []
                for week, (base, star) in enumerate(periods, 2):
                    points = {p.player_id: float(star if p.player_id == 16 else base) for p in players}
                    forecasts = tuple(Forecast(p, (points[p.player_id],)) for p in players)
                    options = chip_options(forecasts, state, inventory, rules, week, 1, free_only=True)
                    chosen = next(row for row in options if row.chip == (chip if week == use else None))
                    state, inventory = chosen.carried, chosen.inventory
                    xi = chosen.transfer.weekly_lineups[0]
                    captain = max(points[p] for p in xi)
                    # Chip option already includes Bench Boost or extra captain points.
                    net = chosen.expected_points + captain
                    total += net
                    weeks.append({"week": week, "net": net, "used": chosen.chip,
                                  "bank": state.bank_tenths, "free_transfers": state.free_transfers,
                                  "owned_target": 16 in dict(state.purchase_prices)})
                results.append({"scenario": scenario, "chip": chip, "policy": policy,
                                "net": total, "weeks": weeks})
    return {"classification": "Synthetic mechanism only; no empirical forecast or outcome",
            "weights": "equal illustrative scenario weights, not estimated probabilities",
            "results": results}


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
