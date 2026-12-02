"""Load manually supplied manager state without guessing private team details."""

from fpl_engine.chips import Chip, ChipState, SeasonRules, violates_free_hit_gap
from fpl_engine.transfers import SquadState


def manual_state(settings: dict, rules: SeasonRules, week: int) -> tuple[SquadState, ChipState]:
    required = {"purchase_prices", "bank_tenths", "free_transfers", "played_chips"}
    missing = sorted(required - settings.keys())
    if missing:
        raise ValueError(f"Missing manager state: {', '.join(missing)}")
    prices = tuple(tuple(row) for row in settings["purchase_prices"])
    if (
        len(prices) != 15
        or any(len(row) != 2 or any(type(value) is not int or value <= 0 for value in row)
               for row in prices)
        or len(dict(prices)) != 15
    ):
        raise ValueError("Provide 15 unique positive player IDs with their purchase prices")
    bank, free = settings["bank_tenths"], settings["free_transfers"]
    if type(bank) is not int or bank < 0 or type(free) is not int or not 0 <= free <= rules.free_transfer_cap:
        raise ValueError("Bank and free transfers must be valid integer values")
    ledger = ChipState()
    for played_week, name in settings["played_chips"]:
        chip = Chip(name)
        if not 1 <= played_week < week or (ledger.played and played_week <= ledger.played[-1][0]):
            raise ValueError("Played chips must be ordered and precede the planning week")
        windows = [rule for rule in rules.chips.allowances
                   if rule.chip == chip and rule.first_week <= played_week <= rule.last_week]
        if len(windows) != 1:
            raise ValueError("Played chip is outside the verified rule window")
        window = windows[0]
        used = sum(previous_chip == chip and window.first_week <= previous <= window.last_week
                   for previous, previous_chip in ledger.played)
        if used >= window.count or chip == Chip.FREE_HIT and violates_free_hit_gap(
            rules.chips, ledger, played_week,
        ):
            raise ValueError("Played chip conflicts with the season allowance or gap")
        ledger = ChipState(ledger.played + ((played_week, chip),))
    return SquadState(prices, bank, free), ledger
