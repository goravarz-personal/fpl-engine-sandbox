"""Retain public team shots against digest-pinned match identity archives."""

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import build_opener
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fpl_engine.live import NoRedirect
from fpl_engine.providers import fetch_json
from research.tools.official_team_shots import API, ARCHIVES, ROOT, admit


def capture(groups, destination):
    destination.mkdir()
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=5)
    client = build_opener(NoRedirect())
    manifest = {}
    with ZipFile(destination / "captures.zip", "x", compression=ZIP_DEFLATED) as bundle:
        for group in groups:
            path = ROOT / "experiments/context" / group / "captures.zip"
            if sha256(path.read_bytes()).hexdigest() != ARCHIVES[group]:
                raise ValueError("Context digest changed")
            with ZipFile(path) as context:
                for member in sorted(m for m in context.namelist() if m.endswith("/evidence.json")):
                    doc = json.loads(context.read(member))
                    identity = doc["mapping"]
                    fixture, code = identity["fixture_id"], identity["provider_match_code"]
                    if str(fixture) in manifest:
                        raise ValueError("Duplicate official fixture")
                    match_bytes = context.read(member.removesuffix("evidence.json") + "match.json")
                    if sha256(match_bytes).hexdigest() != doc["receipts"]["match"]["sha256"]:
                        raise ValueError("Context match receipt changed")
                    match_meta = {"context_archive": group, "context_member": member, "provider_match_code": code}
                    try:
                        raw, receipt = fetch_json(client, f"{API}/v3/matches/{code}/stats", cutoff)
                        entry = match_meta | {"bytes": len(raw), "sha256": receipt["sha256"],
                                              "url": receipt["source"], "received_at": receipt["received_at"],
                                              "http_status": 200, "http_date": receipt["http_date"]}
                        admit(raw, entry, json.loads(match_bytes))
                    except (OSError, ValueError) as exc:
                        manifest[str(fixture)] = match_meta | {"error": str(exc)}
                        continue
                    bundle.writestr(ZipInfo(f"{fixture}.json"), raw, compress_type=ZIP_DEFLATED)
                    manifest[str(fixture)] = entry
    (destination / "receipts.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("groups", nargs="+", choices=ARCHIVES)
    args = parser.parse_args()
    result = capture(args.groups, args.destination)
    print(f"{sum('sha256' in entry for entry in result.values())}/{len(result)} verified receipts")
