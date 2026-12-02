from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ops.gw15_locked import REVISION, locked_configuration, restore
from ops.run_guarded_plan import configuration_digest


class LockedGW15Tests(unittest.TestCase):
    def test_restores_pinned_code_and_stable_configuration(self):
        with TemporaryDirectory() as one, TemporaryDirectory() as two:
            a, b = (restore(Path(p)) for p in (one, two))
            config, digest = configuration_digest(a)
            self.assertEqual(configuration_digest(b)[1], digest)
            self.assertEqual(config, locked_configuration() | {"model_revision": REVISION})
            self.assertEqual(config["deadline"], "2026-12-12T13:30:00+00:00")
            self.assertEqual(config["capture_window_hours"], 6)
            self.assertTrue((Path(one) / "fpl_engine/live.py").is_file())
