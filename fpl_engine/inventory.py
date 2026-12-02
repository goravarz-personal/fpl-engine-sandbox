"""Inventory a legacy bundle without extracting or executing its contents."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from typing import BinaryIO


def sha256(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def inventory(path: Path) -> dict:
    with path.open("rb") as source:
        archive_digest = sha256(source)
        source.seek(0)
        with zipfile.ZipFile(source) as archive:
            members = []
            for index, member in enumerate(archive.infolist()):
                if member.is_dir():
                    continue
                with archive.open(member) as content:
                    digest = sha256(content)
                members.append({
                    "index": index,
                    "path": member.filename,
                    "bytes": member.file_size,
                    "sha256": digest,
                })
    return {"archive_sha256": archive_digest, "members": members}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(args.archive), indent=2))


if __name__ == "__main__":
    main()
