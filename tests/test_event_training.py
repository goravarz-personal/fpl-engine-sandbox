from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from fpl_engine.evaluation import DeadlineSnapshot
from fpl_engine.event_training import FEATURE_NAMES, event_row
from fpl_engine.forecast import Fixture, Observation, Player


class EventTrainingTests(unittest.TestCase):
    def test_binds_confirmed_target_to_origins_and_ignores_late_history(self):
        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        captured = deadline - timedelta(hours=1)
        kickoff = deadline + timedelta(hours=1)
        prior_kickoff = kickoff - timedelta(days=3)
        target = Observation(7, "DEF", 2, 13, 9, kickoff + timedelta(hours=3),
                             True, {"goals_scored": 1, "minutes": 90})
        capture = DeadlineSnapshot(
            13, deadline, captured, captured, (Player(7, 1, "MID", 50),),
            (Fixture(1, 12, 2, 1, prior_kickoff, True), Fixture(2, 13, 1, 2, kickoff, False)),
            frozenset({12, 13}), (Observation(7, "MID", 1, 12, 3, captured, True),
                                  Observation(7, "MID", 3, 12, 99, deadline, True)),
        )
        row = event_row(capture, target)
        features = dict(zip(FEATURE_NAMES, row.features))
        self.assertEqual(row.position, "MID")
        self.assertEqual(features["hours_since_confirmed_league_kickoff"], 72)
        self.assertEqual(features["prior_fixture_points_mean"], 3)
        self.assertEqual(row.targets["goals_scored"], 1)
        self.assertEqual(row.targets["fpl_points"], 9)
        with self.assertRaisesRegex(ValueError, "scheduled kickoff"):
            event_row(capture, replace(target, available_at=kickoff))

    def test_context_admission_checks_receipt_and_future_weather(self):
        from hashlib import sha256
        import json

        from fpl_engine.context_inputs import load_context
        from fpl_engine.snapshots import CaptureEvidence

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        capture = deadline - timedelta(hours=1)
        payload = {"season": "2026-27", "weather": [{
            "fixture_id": 2, "issued_at": capture.isoformat(), "temperature_c": 8, "wind_kph": 12,
        }]}

        def load():
            body = json.dumps(payload).encode()
            record = CaptureEvidence("fixture", "version", sha256(body).hexdigest(),
                                     capture, capture, "verified fixture receipt")
            return load_context(body, record, season="2026-27", deadline=deadline)

        context = load()
        self.assertEqual(context.weather[0].temperature_c, 8)
        kickoff = deadline + timedelta(hours=1)
        snapshot = DeadlineSnapshot(
            13, deadline, capture, capture, (Player(7, 1, "MID", 50),),
            (Fixture(2, 13, 1, 2, kickoff, False),), frozenset({13}), (),
        )
        label = Observation(7, "MID", 2, 13, 9, kickoff + timedelta(hours=3), True)
        self.assertEqual(event_row(snapshot, label, context=context).features[-2:], (8, 12))
        payload["weather"][0]["issued_at"] = deadline.isoformat()
        with self.assertRaisesRegex(ValueError, "after its capture"):
            load()

    def test_export_joins_only_original_eligible_player_fixture_labels(self):
        from hashlib import sha256
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from fpl_engine.event_training import export_finalized_events
        from fpl_engine.official import API

        deadline = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        early = deadline - timedelta(hours=1)
        kickoff = deadline + timedelta(hours=1)
        late = kickoff + timedelta(hours=3)
        snapshot = DeadlineSnapshot(
            13, deadline, early, early, (Player(7, 1, "MID", 50),),
            (Fixture(2, 13, 1, 2, kickoff, False),), frozenset({13}), (), season="2026-27",
        )
        with TemporaryDirectory() as directory, patch("fpl_engine.settlement.archived_snapshot",
                                                     return_value=({}, "test", snapshot)):
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "Run settle-archive"):
                export_finalized_events(root, root)
            dest = root / "test"
            dest.mkdir()
            normalized = json.dumps({"season": "2026-27", "week": 13,
                                     "finalized_at": late.isoformat()}).encode()
            (dest / "outcomes.json").write_bytes(normalized)
            (dest / "identity.json").write_text(json.dumps({
                "recommendation_sha256": "test", "outcomes_sha256": sha256(normalized).hexdigest(),
            }))
            details = [{"fixture": 2, "stats": [{"identifier": "minutes", "value": 90, "points": 2}]}]
            bodies = {
                "bootstrap": {"events": [{"id": 13, "finished": True, "data_checked": True,
                                          "deadline_time": deadline.isoformat()}]},
                "event": {"elements": [{"id": 7, "explain": details}, {"id": 8, "explain": details}]},
            }
            receipts = {}
            for (name, body), endpoint in zip(bodies.items(), ("bootstrap-static/", "event/13/live/")):
                raw = json.dumps(body).encode()
                (dest / f"{name}.json").write_bytes(raw)
                receipts[name] = {"source": API + endpoint, "sha256": sha256(raw).hexdigest(),
                                  "received_at": late.isoformat()}
            (dest / "receipts.json").write_text(json.dumps(receipts))
            result = export_finalized_events(root, root)
            self.assertEqual(result["excluded"], {"not_in_deadline_player_fixture_universe": 1})
            row, = result["rows"]
            self.assertEqual(row["player_id"], 7)
            self.assertEqual(row["targets"]["minutes"], 90)
            self.assertEqual(row["targets"]["fpl_points"], 2)
            self.assertIn(None, row["features"])

    def test_evaluation_uses_one_digest_bound_holdout_for_both_models(self):
        from hashlib import sha256
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from threadpoolctl import threadpool_limits

        from fpl_engine.event_training import evaluate_event_exports

        cutoff = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            entries = []
            for week, deadline, points in ((12, cutoff - timedelta(days=7), 4), (13, cutoff, 6)):
                raw = json.dumps({
                    "season": "2026-27", "week": week, "feature_names": ["home", "rest"],
                    "rows": [{
                        "player_id": 7, "fixture_id": week, "position": "MID",
                        "feature_available_at": (deadline - timedelta(hours=1)).isoformat(),
                        "deadline": deadline.isoformat(),
                        "outcome_available_at": (deadline + timedelta(days=1)).isoformat(),
                        "features": [1, 72], "targets": {"fpl_points": points},
                    }],
                }).encode()
                path = root / f"week-{week}.json"
                path.write_bytes(raw)
                entries.append({"path": path.name, "sha256": sha256(raw).hexdigest()})
            manifest.write_text(json.dumps({"exports": entries, "ablation_groups": {"without_rest": ["rest"]}}))
            with threadpool_limits(limits=1):
                result = evaluate_event_exports(manifest, target="fpl_points", holdout_start=cutoff,
                                               audit_at=cutoff + timedelta(days=2))
            expected = {"full": {"rows": 1, "mae": 2}, "without_rest": {"rows": 1, "mae": 2}}
            self.assertEqual(result["models"], {"mean": expected, "hist_gradient_boosting": expected})
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                evaluate_event_exports(manifest, target="fpl_points", holdout_start=cutoff,
                                       audit_at=cutoff + timedelta(days=2))


class EventTargetCoverageTests(unittest.TestCase):
    def test_explicit_zero_and_missing_event_labels_are_distinct(self):
        from fpl_engine.event_training import target_coverage

        rows = [{"position": "DEF", "targets": {"clean_sheets": 0, "assists": 1}},
                {"position": "DEF", "targets": {"clean_sheets": 1, "saves": None}}]
        result = target_coverage(rows)["DEF"]["targets"]
        self.assertEqual(result["clean_sheets"], {"observed": 2, "zero": 1, "missing": 0})
        self.assertEqual(result["assists"], {"observed": 1, "zero": 0, "missing": 1})
        self.assertEqual(result["saves"], {"observed": 0, "zero": 0, "missing": 2})

    def test_single_fixture_can_use_reported_aggregate_but_double_stays_sparse(self):
        from fpl_engine.event_training import fixture_event_values

        explanation = {"fixture": 11, "stats": [{"identifier": "minutes", "value": 90}]}
        element = {"stats": {"minutes": 90, "assists": 0, "saves": 4}, "explain": [explanation]}
        self.assertEqual(fixture_event_values(element, explanation, single_club_fixture=True),
                         {"minutes": 90, "assists": 0, "saves": 4})
        self.assertEqual(fixture_event_values(element, explanation, single_club_fixture=False),
                         {"minutes": 90})
        with self.assertRaisesRegex(ValueError, "disagrees"):
            fixture_event_values(element | {"stats": {"minutes": 89}}, explanation,
                                 single_club_fixture=True)

    def test_reported_starts_distinguish_nonstarter_and_unattributable_double(self):
        from fpl_engine.event_training import fixture_event_values, target_coverage

        first = {"fixture": 1, "stats": [{"identifier": "minutes", "value": 20}]}
        second = {"fixture": 2, "stats": [{"identifier": "minutes", "value": 70}]}
        starter = {"stats": {"starts": 1}, "explain": [second]}
        substitute = {"stats": {"starts": 0}, "explain": [first]}
        double = {"stats": {"starts": 1}, "explain": [first, second]}
        values = [
            fixture_event_values(starter, second, single_club_fixture=True),
            fixture_event_values(substitute, first, single_club_fixture=True),
            fixture_event_values(double, first, single_club_fixture=False),
        ]
        report = target_coverage([{"position": "DEF", "targets": row} for row in values])
        self.assertEqual(report["DEF"]["targets"]["starts"], {"observed": 2, "zero": 1, "missing": 1})
