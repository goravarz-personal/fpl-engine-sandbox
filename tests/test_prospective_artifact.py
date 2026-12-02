from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import unittest
from zipfile import ZipFile


class ProspectiveArtifactTests(unittest.TestCase):
    def test_gw13_archive_binds_a_legal_hypothetical_squad(self):
        root = Path(__file__).resolve().parents[1] / "experiments/prospective/2026-27-gw13"
        evidence = json.loads((root / "evidence.json").read_bytes())
        recommendation = (root / "recommendation.json").read_bytes()
        self.assertEqual(sha256(recommendation).hexdigest(), evidence["recommendation_sha256"])
        record = json.loads(recommendation)
        archive_path = root / "captures.zip"
        self.assertEqual(sha256(archive_path.read_bytes()).hexdigest(), evidence["capture_archive_sha256"])
        with ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(Counter(entry["sha256"] for entry in manifest.values()),
                             Counter(record["input_digests"]))
            for name, entry in manifest.items():
                self.assertEqual(sha256(archive.read(f"{name}.json")).hexdigest(), entry["sha256"])
                self.assertLessEqual(datetime.fromisoformat(entry["received_at"]),
                                     datetime.fromisoformat(record["frozen_at"]))
            players = json.loads(archive.read("players.json"))["players"]
            bootstrap = json.loads(archive.read("raw_bootstrap.json"))
        deadline = next(event["deadline_time"] for event in bootstrap["events"]
                        if event["id"] == record["week"])
        self.assertEqual(datetime.fromisoformat(deadline), datetime.fromisoformat(record["deadline"]))
        self.assertLess(datetime.fromisoformat(record["frozen_at"]), datetime.fromisoformat(deadline))
        self.assertTrue(record["hypothetical_draft"])
        ids = record["starters"] + record["bench"]
        pool = {player["player_id"]: player for player in players}
        self.assertEqual(len(set(ids)), 15)
        self.assertEqual(Counter(pool[player]["position"] for player in ids),
                         {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3})
        self.assertLessEqual(max(Counter(pool[player]["club"] for player in ids).values()), 3)
        self.assertTrue(all(pool[player]["buyable"] for player in ids))
        total = sum(pool[player]["price_tenths"] for player in ids)
        self.assertEqual(total, evidence["spent_tenths"])
        self.assertLessEqual(total, bootstrap["game_settings"]["squad_total_spend"])

    def test_official_profile_matches_archived_bootstrap_chip_windows(self):
        root = Path(__file__).resolve().parents[1]
        profile = json.loads((root / "configs/official-2026-27.json").read_bytes())
        with ZipFile(root / "experiments/prospective/2026-27-gw13/captures.zip") as archive:
            bootstrap = json.loads(archive.read("raw_bootstrap.json"))
        names = {"wildcard": "wildcard", "freehit": "free_hit",
                 "bboost": "bench_boost", "3xc": "triple_captain"}
        windows = [{"chip": names[row["name"]], "first_week": row["start_event"],
                    "last_week": row["stop_event"], "count": row["number"]}
                   for row in bootstrap["chips"]]
        self.assertEqual(profile["chips"]["allowances"], windows)
        self.assertEqual(profile["free_transfer_cap"],
                         1 + bootstrap["game_settings"]["max_extra_free_transfers"])

    def test_matched_prior_trial_and_observed_context_have_separate_origins(self):
        from fpl_engine.context_preview import preview
        from fpl_engine.settlement import archived_snapshot

        root = Path(__file__).resolve().parents[1]
        path = root / "experiments/prospective/2026-27-gw13-matched-prior3"
        primary, _, _ = archived_snapshot(path)
        baseline, _, _ = archived_snapshot(path, "benchmark")
        self.assertEqual(primary["initial_state_sha256"], baseline["initial_state_sha256"])
        self.assertEqual(primary["input_digests"], baseline["input_digests"])
        self.assertEqual((primary["forecast_prior_fixtures"], baseline["forecast_prior_fixtures"]), (3, 0))
        context = preview(path, root / "experiments/context/gw12-batch",
                          datetime.fromisoformat("2026-11-30T18:03:40+00:00"))
        self.assertEqual(context["confirmed_prior_team_reports"], 20)
        self.assertTrue(all(item["last_observed_manager"] for item in context["fixtures"]))
        self.assertGreater(datetime.fromisoformat(context["as_of"]),
                           datetime.fromisoformat(primary["frozen_at"]))
