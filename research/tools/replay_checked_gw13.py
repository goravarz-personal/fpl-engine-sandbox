"""Reproduce checked GW13 settlement from the retained public receipts."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fpl_engine.settlement import settle_artifact

ROOT = Path("experiments/prospective")
RECEIPTS = Path("experiments/settlements/2026-27-gw13-receipts.zip")
FROZEN = {"original": ("2026-27-gw13", "recommendation"),
          "prior_three": ("2026-27-gw13-matched-prior3", "recommendation"),
          "lag_reference": ("2026-27-gw13-matched-prior3", "benchmark")}


def run():
    with TemporaryDirectory() as tmp:
        output = Path(tmp)
        inputs = output / "source"
        inputs.mkdir()
        with ZipFile(RECEIPTS) as archive:
            for name in ("bootstrap.json", "event.json", "receipts.json"):
                (inputs / name).write_bytes(archive.read(name))
        results = {}
        for key, (name, variant) in FROZEN.items():
            report = settle_artifact(ROOT / name, output, variant=variant, shared_receipts=inputs)
            report.pop("location", None)
            if report["status"] != "settled":
                raise ValueError("Stored GW13 outcomes must be checked")
            results[key] = report
    return {"classification": "Officially settled, genuinely frozen hypothetical plans",
            "receipt": str(RECEIPTS), "results": results}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
