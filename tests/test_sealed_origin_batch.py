from pathlib import Path
import unittest

from research.tools.sealed_origin_batch import batch, consolidate


class SealedOriginBatchTests(unittest.TestCase):
    def test_missing_origin_is_not_reported_as_full_cohort(self):
        row = dict.fromkeys(("net_points", "gross_points", "hit_points", "xi_points",
                             "captain_points", "autosub_points"), 40) | {"status": "scored"}
        records = [
            {"week": 10, "decisions": {"base": row, "new": row | {"net_points": 45}}},
            {"week": 11, "decisions": {"base": row, "new": {"status": "incomplete_checked_outcomes"}}},
        ]
        complete = consolidate(records[:1], "base", ["new"])["new"]
        self.assertEqual(complete["complete_cohort_net_delta"], 5)
        blocked = consolidate(records, "base", ["new"])["new"]
        self.assertEqual(blocked["blocked_rounds"], [11])
        self.assertIsNone(blocked["complete_cohort_net_delta"])

    def test_manifest_refuses_removed_duplicate_or_reordered_rounds(self):
        for observed in ([10], [10, 10], [11, 10]):
            with self.subTest(observed=observed), self.assertRaisesRegex(ValueError, "chronological"):
                batch({"baseline_decision": "base", "challenger_decisions": ["new"],
                       "expected_weeks": [10, 11], "origins": [{"week": w} for w in observed]}, Path("/"))

    def test_registration_must_match_cohort_and_predate_first_deadline(self):
        from datetime import datetime, timezone
        from email.utils import format_datetime
        from hashlib import sha256
        from io import BytesIO
        import json
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from research.tools.sealed_origin_batch import verify_plan

        plan = {"season": "2026-27", "revision": "example", "expected_weeks": [14, 15],
                "baseline_decision": "base", "challenger_decisions": ["new"]}
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr("plan.json", json.dumps(plan))
        delivery = stream.getvalue()
        digest = sha256(delivery).hexdigest()
        observed = datetime(2026, 12, 4, tzinfo=timezone.utc)
        metadata = {"name": "registration", "digest": f"sha256:{digest}", "created_at": observed.isoformat(),
                    "workflow_run": {"repository_id": 1, "id": 2}}
        response = (f"HTTP/1.1 200 OK\nDate: {format_datetime(observed)}\n\n" + json.dumps(metadata)).encode()
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "plan.zip").write_bytes(delivery)
            (root / "http.txt").write_bytes(response)
            config = plan | {"registration": {"delivery": "plan.zip", "delivery_sha256": digest,
                             "provider_response": "http.txt", "provider_sha256": sha256(response).hexdigest(),
                             "identity": {"repository": 1, "run": 2, "artifact_name": "registration"}}}
            deadline = datetime(2026, 12, 5, tzinfo=timezone.utc)
            self.assertEqual(verify_plan(config, root, deadline)["artifact_sha256"], digest)
            with self.assertRaisesRegex(ValueError, "predeadline"):
                verify_plan(config, root, observed)
            with self.assertRaisesRegex(ValueError, "fixed cohort"):
                verify_plan(config | {"expected_weeks": [14]}, root, deadline)
