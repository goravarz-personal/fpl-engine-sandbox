import hashlib
import tempfile
import unittest
import warnings
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fpl_engine.inventory import inventory


class InventoryTests(unittest.TestCase):
    def test_hashes_bytes_and_preserves_duplicate_members(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("nested/", b"")
                archive.writestr("nested/source.csv", b"first")
                with warnings.catch_warnings():
                    warnings.filterwarnings("ignore", message="Duplicate name:")
                    archive.writestr("nested/source.csv", b"second")

            result = inventory(path)
            self.assertEqual(result["archive_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(result["members"], [
                {
                    "index": index,
                    "path": "nested/source.csv",
                    "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
                for index, content in enumerate((b"first", b"second"), start=1)
            ])
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_invalid_zip_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.zip"
            path.write_bytes(b"invalid")
            with self.assertRaises(BadZipFile):
                inventory(path)
