"""Collect official public source receipts without invoking a forecast."""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.request import build_opener

from fpl_engine.live import NoRedirect
from fpl_engine.official import read_public
from fpl_engine.settlement import json_bytes


def capture(root, run, attempt):
    if not all(value.isascii() and value.isdecimal() for value in (run, attempt)):
        raise ValueError("Expected numeric run identity")
    stage = root / "acceptance" / f"{run}-{attempt}"
    stage.mkdir(parents=True)
    receipts = {}
    client = build_opener(NoRedirect())
    for name, endpoint in (("bootstrap", "bootstrap-static/"), ("fixtures", "fixtures/")):
        body, evidence = read_public(client, endpoint)
        payload = json.loads(body)
        if ((name == "bootstrap" and not {"events", "elements", "teams"} <= payload.keys())
                or (name == "fixtures" and not (isinstance(payload, list) and payload))):
            raise ValueError(f"Unexpected public FPL {name} shape")
        (stage / f"{name}.json").write_bytes(body)
        receipts[name] = {"source": evidence.source, "sha256": evidence.digest,
                          "received_at": evidence.available_at.isoformat()}
    (stage / "receipts.json").write_bytes(json_bytes(receipts))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("run")
    parser.add_argument("attempt")
    args = parser.parse_args()
    capture(args.stage, args.run, args.attempt)
