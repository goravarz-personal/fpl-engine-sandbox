import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from fpl_engine.archive import seal_archive
from fpl_engine.settlement import archived_snapshot


class ArchiveTests(unittest.TestCase):
    def test_packages_frozen_pair_checks_captures_and_preserves_existing_output(self):
        original = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw13-matched-prior3"
        evidence = json.loads((original / "evidence.json").read_bytes())
        digests = evidence["recommendation_sha256"], evidence["benchmark_sha256"]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "plan"
            captures = source / "captures"
            captures.mkdir(parents=True)
            for name in ("recommendation.json", "benchmark.json"):
                (source / name).write_bytes((original / name).read_bytes())
            with ZipFile(original / "captures.zip") as package:
                package.extractall(captures)
            destination = root / "sealed"
            seal_archive(source, destination, *digests)
            for variant, expected in zip(("recommendation", "benchmark"), digests):
                _, actual, _ = archived_snapshot(destination, variant)
                self.assertEqual(actual, expected)
                self.assertEqual((destination / f"{variant}.json").read_bytes(),
                                 (original / f"{variant}.json").read_bytes())
            with self.assertRaises(FileExistsError):
                seal_archive(source, destination, *digests)
            (captures / "history.json").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Capture receipt digest mismatch"):
                seal_archive(source, root / "rejected", *digests)
            self.assertFalse((root / "rejected").exists())
