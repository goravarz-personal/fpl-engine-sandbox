"""Execute and checkpoint the preregistered 2023/24 ownership grid."""
import argparse
from itertools import product
import json
from pathlib import Path

from research.tools.continuous_ownership import run


def cases():
    for budget, free, draft, paid in product(
        (950, 1000), (1, 2), ("projected", "budget_hold"), (0, 1)
    ):
        yield {"budget": budget, "opening_free": free, "opening_policy": draft,
               "paid_allowance": paid, "requested_policies": ("recent_five", "midfield_opponent")}


def experiment(source, calendar, options):
    return run(source, first=29, last=38, calendar_files=calendar, ownership_options=options)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("teams", type=Path)
    parser.add_argument("--cell", type=int, choices=range(16))
    args = parser.parse_args()
    options = list(cases())
    if args.cell is not None:
        options = [options[args.cell]]
    for case in options:
        print(json.dumps(experiment(args.archive, (args.fixtures, args.teams), case)), flush=True)
