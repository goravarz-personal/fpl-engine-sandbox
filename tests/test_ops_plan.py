import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ops.run_guarded_plan import guarded_plan


class GuardedOpsTests(unittest.TestCase):
    def test_publish_seal_reuse_and_refuse_changed_configuration(self):
        archive = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw13-matched-prior3"
        original = json.loads((archive / "recommendation.json").read_bytes())
        digests = json.loads((archive / "evidence.json").read_bytes())
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "plan.json"
            settings = {key: original[key] for key in ("season", "week", "deadline")}
            settings.update(provider="official", capture_window_hours=6)
            config.write_text(json.dumps(settings))

            def stage(_, recommendation, captures, benchmark):
                copyfile(archive / "recommendation.json", recommendation)
                copyfile(archive / "benchmark.json", benchmark)
                captures.mkdir()
                with ZipFile(archive / "captures.zip") as package:
                    package.extractall(captures)
                return {"sha256": digests["recommendation_sha256"],
                        "benchmark": {"sha256": digests["benchmark_sha256"]}}

            with patch("ops.run_guarded_plan.plan", side_effect=stage) as plan:
                output = root / "sealed"
                self.assertEqual(guarded_plan(config, output, paired=True)["status"], "created")
                self.assertEqual(guarded_plan(config, output, paired=True)["status"], "already_sealed")
                plan.assert_called_once()
                config.write_text(json.dumps(settings | {"capture_window_hours": 1}))
                with self.assertRaisesRegex(ValueError, "different plan configuration"):
                    guarded_plan(config, output, paired=True)

    def test_gw15_runner_refuses_an_enlarged_window_before_fetch(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "plan.json"
            config.write_text(json.dumps({"provider": "official", "week": 15,
                                          "deadline": "2026-12-12T13:30:00Z", "capture_window_hours": 7}))
            with patch("ops.run_guarded_plan.plan") as plan:
                with self.assertRaisesRegex(ValueError, "guarded"):
                    guarded_plan(config, root / "sealed", paired=True)
                plan.assert_not_called()
