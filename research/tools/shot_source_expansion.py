"""Join pinned Premier League team-shot sources across earlier completed seasons."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

from fpl_engine.snapshots import CaptureEvidence
from research.tools.keeper_shot_evidence import modern_evidence

RECEIPTS = Path(__file__).resolve().parents[1] / "sources/shot-source-expansion-receipts.json"


def evidence_for(receipt, body):
    received = datetime.fromisoformat(receipt["received_at"])
    if received.utcoffset() is None or receipt["http_status"] != 200:
        raise ValueError("Shot evidence requires a dated, successful source receipt")
    if len(body) != receipt["bytes"] or sha256(body).hexdigest() != receipt["sha256"]:
        raise ValueError("Shot evidence no longer matches the pinned source receipt")
    return CaptureEvidence(receipt["url"], receipt["sha256"], receipt["sha256"], received, received,
                           "Retained source receipt, not historical first-publication evidence")


def run(root, *, download=False):
    manifest = json.loads(RECEIPTS.read_bytes())
    results = {}
    for season, receipts in manifest.items():
        folder = root / season
        observed = []
        for filename, receipt in receipts.items():
            path = folder / filename
            if download and not path.exists():
                with urlopen(receipt["url"], timeout=30) as response:
                    payload = response.read(receipt["bytes"] + 1)
                evidence_for(receipt, payload)
                folder.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as target:
                    target.write(payload)
            observed.append(evidence_for(receipt, path.read_bytes()).available_at)
        digests = {filename: receipt["sha256"] for filename, receipt in receipts.items()}
        results[season] = {
            "first_publication_verified": False,
            "receipt_available_at": max(observed).isoformat(),
            **modern_evidence(folder, folder / "merged_gw.csv", fixture_digests=digests,
                              player_digest=digests["merged_gw.csv"], shot_name="shots.csv"),
        }
    return {"classification": "Exploratory completed-match joins; team on-target totals are not goalkeeper shot links",
            "source_receipts": str(RECEIPTS.relative_to(RECEIPTS.parents[2])), "seasons": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.root, download=args.download), sort_keys=True, indent=2))
