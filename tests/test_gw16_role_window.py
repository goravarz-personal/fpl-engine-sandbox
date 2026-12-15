from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from ops.gw16_role_window import ENGINE, authorization, engine_config, gate, prepare


class GW16RoleWindowTests(TestCase):
    def test_exact_window_and_reserved_publication_margin(self):
        owner = authorization()
        opening, deadline = (datetime.fromisoformat(owner[k]) for k in ("opening", "deadline"))
        self.assertEqual(gate(opening - timedelta(microseconds=1), owner), "outside_authorized_window")
        self.assertEqual(gate(opening, owner), "open")
        self.assertEqual(gate(deadline - timedelta(minutes=30), owner), "insufficient_publication_time")
        self.assertEqual(gate(deadline, owner), "outside_authorized_window")

    def test_closed_window_leaves_no_capture_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("ops.gw16_role_window.gate", return_value="outside_authorized_window"):
                self.assertEqual(prepare(root / "ledger", root / "stage"), "outside_authorized_window")
            self.assertFalse((root / "stage").exists())

    def test_pinned_role_config_preserves_trial_shape(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            conf = json.loads(engine_config(root, authorization()).read_bytes())
            self.assertEqual((conf["week"], conf["horizon"], conf["history_weeks"]), (16, 1, 8))
            self.assertEqual(conf["model_revision"], ENGINE)
            self.assertTrue(conf["role_window_trial"] and conf["free_only"])
            self.assertEqual(conf["benchmark_policy"], "matched_lag")
            self.assertNotIn("club_games", conf)
            self.assertEqual(conf["squad"]["free_transfers"], 1)
            self.assertEqual(conf["squad"]["played_chips"], [])
