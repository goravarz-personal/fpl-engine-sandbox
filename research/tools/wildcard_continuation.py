"""Value each permitted Wildcard date on its own carried ownership path."""

from dataclasses import replace

from fpl_engine.chips import Chip, chip_options
from fpl_engine.transfers import NoLegalPlan


def wildcard_paths(forecasts, initial, inventory, rules, start_week):
    """Enumerate now, defer and preserve on one common origin's projections.

    Every path carries paid prices, bank and free transfers. Future price
    marks are held fixed. Only one Wildcard may be consumed in each path.
    """
    if not forecasts or not forecasts[0].weekly_points:
        raise ValueError("Wildcard comparison needs a nonempty common horizon")
    horizon = len(forecasts[0].weekly_points)
    if any(len(row.weekly_points) != horizon for row in forecasts):
        raise ValueError("Wildcard comparison needs a nonempty common horizon")
    if start_week + horizon - 1 > rules.final_week:
        raise ValueError("Wildcard comparison extends beyond the season")
    wildcard_rules = replace(rules.chips, allowances=tuple(
        row for row in rules.chips.allowances if row.chip == Chip.WILDCARD
    ))
    candidates = [None, *(
        week for week in range(start_week, start_week + horizon)
        if any(window.first_week <= week <= window.last_week for window in wildcard_rules.allowances)
    )]
    results = {}
    for use in candidates:
        state, ledger = initial, inventory
        weeks = []
        for offset in range(horizon):
            week = start_week + offset
            vectors = tuple(replace(row, weekly_points=row.weekly_points[offset:]) for row in forecasts)
            if week != use:
                # An unused chip need not be solved at this deadline.
                allowed = replace(wildcard_rules, allowances=())
            else:
                allowed = wildcard_rules
            try:
                options = chip_options(vectors, state, ledger, allowed, week, horizon - offset,
                                       free_only=True, include_captain=True, include_future_captains=True,
                                       free_transfer_cap=rules.free_transfer_cap, hit_cost=rules.hit_cost)
            except NoLegalPlan:
                break
            option = next((row for row in options
                           if row.chip == (Chip.WILDCARD if week == use else None)), None)
            if option is None:
                break
            transfer = option.transfer
            xi = transfer.weekly_lineups[0]
            scores = {row.player.player_id: row.weekly_points[0] for row in vectors}
            captain = max(xi, key=lambda pid: (scores[pid], -pid))
            state, ledger = option.carried, option.inventory
            weeks.append({"week": week, "wildcard": option.chip is not None,
                          "net": sum(scores[p] for p in xi) + scores[captain] - transfer.hit_points,
                          "captain": captain, "incoming": transfer.incoming, "outgoing": transfer.outgoing,
                          "bank": state.bank_tenths, "free_transfers": state.free_transfers,
                          "purchase_prices": state.purchase_prices})
        if len(weeks) == horizon:
            results["preserve" if use is None else str(use)] = {
                "net": sum(row["net"] for row in weeks), "weeks": weeks, "played_chips": ledger.played
            }
    return results


def mechanism_example():
    """A scarce transfer case with a premium return and a later fixture swing."""
    from fpl_engine.chips import Allowance, ChipRules, ChipState, SeasonRules
    from fpl_engine.forecast import Forecast, Player
    from fpl_engine.transfers import SquadState

    roles = ["GK"] * 2 + ["DEF"] * 5 + ["MID"] * 5 + ["FWD"] * 3
    vectors = tuple(Forecast(Player(i, i // 3, role, 50), (2, 2, 2))
                    for i, role in enumerate(roles))
    vectors += (Forecast(Player(15, 6, "FWD", 50), (10, 10, 4)),
                Forecast(Player(16, 7, "MID", 50), (1, 5, 11)))
    initial = SquadState(tuple((i, 50) for i in range(15)), 0, 0)
    rules = SeasonRules("synthetic", "mechanism test", 14, 5, 4,
                        ChipRules((Allowance(Chip.WILDCARD, 12, 14),), True))
    return {"classification": "Synthetic fixture swing, projected scores only",
            "paths": wildcard_paths(vectors, initial, ChipState(), rules, 12)}


if __name__ == "__main__":
    import json

    print(json.dumps(mechanism_example(), sort_keys=True, separators=(",", ":")))
