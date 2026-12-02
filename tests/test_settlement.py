from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from fpl_engine.official import SettlementPending
from fpl_engine.settlement import fetch_finalized, settle_artifact
from fpl_engine.snapshots import CaptureEvidence


class SettlementTests(unittest.TestCase):
    def test_pending_then_settled_then_verified_reuse(self):
        artifact = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw13"
        record = json.loads((artifact / "recommendation.json").read_bytes())
        received = datetime.fromisoformat(record["deadline"]) + timedelta(days=3)
        from zipfile import ZipFile

        with ZipFile(artifact / "captures.zip") as archive:
            players = {p["player_id"]: p for p in json.loads(archive.read("players.json"))["players"]}
        labels = {
            "season": record["season"], "week": record["week"], "finalized_at": received.isoformat(),
            "players": [{"player_id": player, "position": players[player]["position"],
                         "points": 2, "appeared": True} for player in record["starters"] + record["bench"]],
        }
        payload = b"{}"
        digest = sha256(payload).hexdigest()
        evidence = CaptureEvidence("https://example.test", digest, digest, received, received, "fixture")
        raw = {name: (payload, evidence) for name in ("bootstrap", "event")}
        with TemporaryDirectory() as root, patch("fpl_engine.settlement.official_outcomes") as fetch, \
             patch("fpl_engine.settlement.datetime") as clock, patch("fpl_engine.weekly.datetime") as audit:
            clock.now.return_value = received + timedelta(seconds=1)
            clock.fromisoformat.side_effect = datetime.fromisoformat
            audit.now.return_value = received + timedelta(seconds=1)
            audit.fromisoformat.side_effect = datetime.fromisoformat
            fetch.side_effect = (SettlementPending(), (labels, raw))
            self.assertEqual(settle_artifact(artifact, Path(root))["status"], "pending")
            result = settle_artifact(artifact, Path(root))
            self.assertEqual(result["report"]["net_points"], 24)
            self.assertEqual(settle_artifact(artifact, Path(root)), result)
            self.assertEqual(fetch.call_count, 2)
            (Path(result["location"]) / "event.json").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "receipt digest"):
                settle_artifact(artifact, Path(root))

    def test_retries_transient_errors_only(self):
        with patch("fpl_engine.settlement.official_outcomes") as fetch, \
             patch("fpl_engine.settlement.sleep") as pause:
            fetch.side_effect = (HTTPError("https://example.test", 503, "unavailable", None, None), "ok")
            self.assertEqual(fetch_finalized({}, b"", 2), "ok")
            pause.assert_called_once_with(1)
            fetch.side_effect = HTTPError("https://example.test", 403, "forbidden", None, None)
            with self.assertRaises(HTTPError):
                fetch_finalized({}, b"", 3)
            self.assertEqual(pause.call_count, 1)

    def test_paired_settlement_requires_same_event_and_reports_delta(self):
        from fpl_engine.settlement import settle_pair

        artifact = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw14"
        primary = {"status": "settled", "location": "/candidate", "report": {"net_points": 60},
                   "event_sha256": "same"}
        benchmark = {"status": "settled", "report": {"net_points": 45}, "event_sha256": "same"}
        with patch("fpl_engine.settlement.settle_artifact", side_effect=(primary, benchmark)) as runner:
            self.assertEqual(settle_pair(artifact, Path("/unused"))["net_points_delta"], 15)
            self.assertEqual(runner.call_args.kwargs, {"variant": "benchmark", "shared_receipts": Path("/candidate")})
        with patch("fpl_engine.settlement.settle_artifact",
                   side_effect=(primary, benchmark | {"event_sha256": "different"})):
            with self.assertRaisesRegex(ValueError, "identical finalized"):
                settle_pair(artifact, Path("/unused"))


    def test_pair_fetches_one_official_event_for_both_squads(self):
        from fpl_engine.settlement import settle_pair

        artifact = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw14"
        candidate, benchmark = (
            json.loads((artifact / f"{variant}.json").read_bytes())
            for variant in ("recommendation", "benchmark")
        )
        deadline = datetime.fromisoformat(candidate["deadline"])
        received = deadline + timedelta(days=3)
        players = set(candidate["starters"] + candidate["bench"] + benchmark["starters"] + benchmark["bench"])
        bootstrap = {"events": [
            {"id": 1, "deadline_time": "2026-08-15T12:00:00+00:00"},
            {"id": candidate["week"], "deadline_time": candidate["deadline"],
             "finished": True, "data_checked": True},
        ]}
        event = {"elements": [
            {"id": player, "stats": {"total_points": 2, "minutes": 90,
                                      "yellow_cards": 0, "red_cards": 0}}
            for player in sorted(players)
        ]}

        def receipt(body):
            payload = json.dumps(body).encode()
            digest = sha256(payload).hexdigest()
            return payload, CaptureEvidence("https://example.test", digest, digest, received, received, "fixture")

        with TemporaryDirectory() as root, patch("fpl_engine.official.read_public") as fetch, \
             patch("fpl_engine.official.datetime") as public_clock, \
             patch("fpl_engine.settlement.datetime") as clock, patch("fpl_engine.weekly.datetime") as audit:
            for module_clock in (public_clock, clock, audit):
                module_clock.now.return_value = received + timedelta(seconds=1)
                module_clock.fromisoformat.side_effect = datetime.fromisoformat
            fetch.side_effect = (receipt(bootstrap), receipt(event))
            result = settle_pair(artifact, Path(root))
            self.assertEqual(result["status"], "settled")
            self.assertEqual(result["net_points_delta"], 2)
            self.assertEqual(result["score_component_deltas"],
                             {"gross_points": 2, "hit_points": 0, "captain_bonus": 2,
                              "substitution_points_delta": 0, "bench_boost_points": 0})
            self.assertEqual(result, settle_pair(artifact, Path(root)))
            self.assertEqual([call.args[1] for call in fetch.call_args_list],
                             ["bootstrap-static/", f"event/{candidate['week']}/live/"])


class MatchedCalibrationTests(unittest.TestCase):
    def test_calibration_uses_identical_observations_and_reports_missing_coverage(self):
        from fpl_engine.settlement import matched_player_calibration

        observed = [
            {"player_id": 1, "position": "MID", "points": 8},
            {"player_id": 2, "position": "MID", "points": 2},
            {"player_id": 4, "position": "DEF", "points": 4},
        ]
        first = {"1": 6, "2": None, "3": 4}
        second = {"1": 3, "2": 2, "3": 4}
        report = matched_player_calibration(first, second, observed)
        self.assertEqual(report["eligible"], 3)
        self.assertEqual(report["overall"]["players"], 1)
        self.assertEqual(report["by_position"]["DEF"]["players"], 0)
        self.assertEqual(report["actual_seven_plus"]["recommendation"]["mean_error"], -2)
        self.assertEqual(report["overall"]["benchmark"]["mae"], 5)
        with self.assertRaisesRegex(ValueError, "same universe"):
            matched_player_calibration(first, {"1": 3}, observed)


class SettlementBatchTests(unittest.TestCase):
    def test_batch_routes_pairs_and_continues_after_a_corrupt_archive(self):
        from fpl_engine.settlement import settle_archives

        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name, evidence in (
                ("a-broken", "{"),
                ("b-single", '{"recommendation_sha256":"candidate"}'),
                ("c-pair", '{"recommendation_sha256":"candidate","benchmark_sha256":"benchmark"}'),
            ):
                path = root / name
                path.mkdir()
                (path / "evidence.json").write_text(evidence)
            (root / "unsealed").mkdir()
            with patch("fpl_engine.settlement.settle_artifact", return_value={"status": "pending"}) as single, \
                 patch("fpl_engine.settlement.settle_pair", return_value={"status": "settled"}) as pair:
                result = settle_archives(root, root / "output", attempts=1)
            single.assert_called_once_with(root / "b-single", root / "output", 1)
            pair.assert_called_once_with(root / "c-pair", root / "output", 1)
            self.assertEqual(result["errors"], 1)
            self.assertEqual({key: item["status"] for key, item in result["archives"].items()},
                             {"a-broken": "error", "b-single": "pending", "c-pair": "settled"})

    def test_pair_classifies_identical_actions_separately_from_shared_state(self):
        from fpl_engine.settlement import paired_decisions

        archive = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw13-matched-prior3"
        candidate, benchmark = (json.loads((archive / f"{name}.json").read_bytes())
                                for name in ("recommendation", "benchmark"))
        self.assertEqual(paired_decisions(candidate, benchmark),
                         {"changed": [], "identical": True, "shared_starting_state": True})
        self.assertEqual(paired_decisions(candidate, benchmark | {"initial_state_sha256": "different"}),
                         {"changed": [], "identical": True, "shared_starting_state": False})
        self.assertEqual(paired_decisions(candidate, benchmark | {"captain": benchmark["vice"]})["changed"],
                         ["captain"])
