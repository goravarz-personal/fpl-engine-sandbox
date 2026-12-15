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


def parse_transcription(text: str) -> dict:
    """Parse a confirmed plain-text squad without inferring prices or chip use."""
    settings = {}
    players, quotes, chips = [], [], []
    for number, line in enumerate(text.splitlines(), 1):
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        field, *values = words
        try:
            if field in {"current_gameweek", "bank_tenths", "free_transfers"} and len(values) == 1:
                if field in settings:
                    raise ValueError("duplicate resource")
                settings[field] = int(values[0])
            elif field == "player" and len(values) in (2, 3):
                player, paid, *selling = map(int, values)
                players.append((player, paid))
                if selling:
                    quotes.append((player, selling[0]))
            elif field == "played_chips" and values == ["none"] and "played_chips" not in settings and not chips:
                settings["played_chips"] = []
            elif field == "chip" and len(values) == 2 and "played_chips" not in settings:
                chips.append((int(values[0]), values[1]))
            else:
                raise ValueError("unrecognized or incomplete entry")
        except ValueError as error:
            raise ValueError(f"Invalid squad transcription at line {number}: {error}") from error
    if chips:
        settings["played_chips"] = chips
    if players:
        settings["purchase_prices"] = players
    if quotes:
        settings["selling_prices"] = quotes
    if "current_gameweek" not in settings:
        raise ValueError("Squad transcription requires current_gameweek")
    return settings
