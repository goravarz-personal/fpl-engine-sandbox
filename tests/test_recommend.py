from dataclasses import replace
import json
from pathlib import Path
import unittest

from fpl_engine.forecast import Fixture
from fpl_engine.input_archive import read_input_archive
from fpl_engine.recommend import advise


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/sources/official/2026-27-gw14-2026-12-02.zip"
SHA = "7930b506cf58a725537045639e708760b645ee0bdbc4acd19a731c8ece6bb69c"


class RecommendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot, cls.captures = read_input_archive(SOURCE, SHA)
        cls.squad = json.loads((ROOT / "experiments/protocols/gw15-matched-club-games.json").read_bytes())["squad"]
        cls.squad["current_gameweek"] = 14
        cls.rules = json.loads((ROOT / "configs/official-2026-27.json").read_bytes())

    def test_realistic_archived_squad_to_private_advice(self):
        report = advise(self.snapshot, self.captures, self.squad, self.rules)
        self.assertEqual(report["latest_checked_week"], 12)
        self.assertEqual(report["provisional_weeks"], [13])
        self.assertEqual(len(report["player_forecasts"]), 675)
        best = report["alternatives"][report["recommendation"]]
        self.assertEqual((len(best["xi"]), len(best["bench"])), (11, 4))
        self.assertEqual(best["hits"], 0)
        self.assertEqual(best["chip"], "hold")
        self.assertGreaterEqual(best["net_delta_vs_hold"], 0)
        self.assertTrue(any("checked_usage_weeks" in p for p in report["player_forecasts"]))

    def test_incomplete_or_invalid_squad_rejected(self):
        missing = self.squad.copy()
        missing.pop("bank_tenths")
        with self.assertRaisesRegex(ValueError, "bank_tenths"):
            advise(self.snapshot, self.captures, missing, self.rules)
        prices = list(self.squad["purchase_prices"])
        with self.assertRaisesRegex(ValueError, "15 unique"):
            advise(self.snapshot, self.captures, dict(self.squad, purchase_prices=prices[:-1]), self.rules)
        with self.assertRaisesRegex(ValueError, "missing from"):
            advise(self.snapshot, self.captures, dict(self.squad, purchase_prices=prices[:-1]+[[99999, 50]]), self.rules)

    def test_unavailable_buy_targets_and_zero_bank(self):
        owned = dict(self.squad["purchase_prices"])
        players = tuple(p if p.player_id in owned else replace(p, buyable=False) for p in self.snapshot.players)
        report = advise(replace(self.snapshot, players=players), self.captures,
                        dict(self.squad, bank_tenths=0), self.rules)
        for row in report["alternatives"].values():
            self.assertEqual(row["incoming"], [])
            self.assertEqual(row["bank_tenths"], 0)

    def test_double_gameweek_uses_all_assigned_fixtures(self):
        fixtures = self.snapshot.fixtures + (Fixture(1000, 14, 1, 2),)
        report = advise(replace(self.snapshot, fixtures=fixtures), self.captures, self.squad, self.rules)
        self.assertEqual(report["doubles"], {1: 2, 2: 2})
        self.assertIn("fixture average", report["forecast_method"])

    def test_missing_history_has_no_invented_scores(self):
        with self.assertRaisesRegex(ValueError, "No checked"):
            advise(replace(self.snapshot, history=()), self.captures, self.squad, self.rules)

    def test_sequential_and_chip_scenarios_keep_resources_and_remain_advice(self):
        owned = dict(self.squad["purchase_prices"])
        players = tuple(p for p in self.snapshot.players if p.player_id in owned)
        report = advise(replace(self.snapshot, players=players), self.captures, self.squad,
                        self.rules, club_games=3, rolling_sequence=True, compare_chips=True)
        path = report["alternatives"]["rolling_free"]["hypothetical_replans"]
        self.assertEqual(path[0]["week"], 14)
        self.assertTrue(all(step["next_free_transfers"] <= 5 for step in path))
        self.assertEqual(report["alternatives"][report["recommendation"]]["chip"], "hold")
        free_hit = report["chip_scenarios"]["free_hit"]
        self.assertEqual(free_hit["hits"], 0)
        self.assertEqual(free_hit["carried_bank_tenths"], self.squad["bank_tenths"])
        self.assertEqual(free_hit["next_free_transfers"], self.squad["free_transfers"])
        sensitivity = report["rolling_wildcard_sensitivity"]
        self.assertEqual(sensitivity["status"], "feasible")
        self.assertEqual(sensitivity["club_games"], 3)
        self.assertEqual(sensitivity["net_delta"], 0)
        self.assertEqual(sensitivity["wildcard"]["hits"], 0)
        self.assertEqual(sensitivity["ordinary"]["incoming"], [])
        self.assertEqual(sensitivity["wildcard"]["next_free_transfers"], self.squad["free_transfers"])


    def test_confirmed_absence_cannot_start_or_receive_either_armband(self):
        bootstrap_raw, receipt = self.captures["raw_bootstrap"]
        bootstrap = json.loads(bootstrap_raw)
        original = advise(self.snapshot, self.captures, self.squad, self.rules)
        available = original["alternatives"]["hold"]
        captain = available["captain"]
        player = next(row for row in bootstrap["elements"] if row["id"] == captain)
        player.update(status="s", chance_of_playing_next_round=0, news="Suspended",
                      news_added=receipt.available_at.isoformat())
        captures = self.captures | {"raw_bootstrap": (json.dumps(bootstrap).encode(), receipt)}
        updated = advise(self.snapshot, captures, self.squad, self.rules)
        for row in updated["alternatives"].values():
            if row["status"] == "feasible":
                self.assertNotIn(captain, row["xi"])
                self.assertNotIn(captain, (row["captain"], row["vice"]))
        self.assertIn(captain, updated["alternatives"]["hold"]["bench"])

    def test_bench_lists_reserve_keeper_before_outfield_substitutes(self):
        report = advise(self.snapshot, self.captures, self.squad, self.rules)
        positions = {p.player_id: p.position for p in self.snapshot.players}
        for row in report["alternatives"].values():
            if row["status"] == "feasible":
                self.assertEqual(positions[row["bench"][0]], "GK")
                self.assertTrue(all(positions[p] != "GK" for p in row["bench"][1:]))
