"""Collect new public match-sheet receipts for a checked archived round."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fpl_engine.input_archive import read_input_archive
from fpl_engine.providers import structured_from_settlement, structured_from_source


def capture(archive, digest, week, destination, *, checked=None):
    if destination.exists():
        raise FileExistsError(destination)
    snapshot, _ = read_input_archive(archive, digest)
    if checked is not None and week != snapshot.week:
        raise ValueError("Checked receipts must match the archive target round")
    fixtures = [f.fixture_id for f in snapshot.fixtures if f.week == week
                and (checked is not None or f.finished is True)]
    if not fixtures:
        raise ValueError("No completed fixtures in requested historical round")
    destination.mkdir()
    cutoff = datetime.now(timezone.utc) + timedelta(minutes=5)

    def retrieve(fid):
        try:
            if checked is None:
                record = structured_from_source(archive, digest, fid, cutoff, destination / str(fid))
            else:
                record = structured_from_settlement(archive, digest, checked, fid, cutoff, destination / str(fid))
        except (ValueError, OSError) as exc:
            return {"fixture": fid, "error": str(exc)}
        return {"fixture": fid, "available_at": record["available_at"]}

    with ThreadPoolExecutor(max_workers=2) as executor:
        report = list(executor.map(retrieve, fixtures))
    result = destination / "captures.zip"
    with ZipFile(result, "x", compression=ZIP_DEFLATED) as package:
        for path in sorted(destination.glob("*/*.json")):
            package.writestr(ZipInfo(path.relative_to(destination).as_posix()), path.read_bytes(),
                             compress_type=ZIP_DEFLATED)
    return {"source_sha256": digest, "historical_round": week, "receipts": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("week", type=int)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--checked-receipts", type=Path)
    args = parser.parse_args()
    if args.checked_receipts:
        from research.tools.joint_score_distribution import read_checked
        checked = read_checked(args.checked_receipts)
    else:
        checked = None
    print(json.dumps(capture(args.archive, args.sha256, args.week, args.directory, checked=checked),
                     sort_keys=True, indent=2))
