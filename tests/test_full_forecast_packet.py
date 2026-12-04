from hashlib import sha256
from io import BytesIO
import unittest
from zipfile import ZipFile

from research.tools.full_forecast_packet import canonical, verify_provider


def zip_bytes(members):
    handle = BytesIO()
    with ZipFile(handle, "w") as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    return handle.getvalue()


class ForecastPacketTest(unittest.TestCase):
    def test_provider_verification_binds_timestamp_and_bytes(self):
        revision = "a" * 40
        inputs = zip_bytes({"manifest.json": canonical({
            "receipts": {"players": {"available_at": "2026-12-03T18:00:00+00:00"}}
        })})
        common = {"deadline": "2026-12-05T11:00:00+00:00", "week": 14, "season": "2026-27"}
        members = {"inputs.zip": inputs, "rules.json": b"{}", "resources.json": b"{}",
                   "forecasts.json": canonical(common | {
                       "candidate_pool": [{"player_id": 1}], "full_vectors": {"a": {"1": [0] * 5}},
                       "source_sha256": sha256(inputs).hexdigest()})}
        payload = zip_bytes(members | {"manifest.json": canonical(common | {
            "schema": 1, "revision": revision, "authorization": "requires_separate_trial_approval",
            "sha256": {n: sha256(v).hexdigest() for n, v in members.items()}})})
        delivery = zip_bytes({"forecast.zip": payload})
        metadata = canonical({"workflow_run": {"id": 2, "repository_id": 1, "head_sha": revision},
                              "name": "example", "digest": "sha256:" + sha256(delivery).hexdigest(),
                              "created_at": "2026-12-04T10:00:00+00:00"})
        def receipt(value):
            return f"HTTP/1.1 200 OK\nDate: {value}\n\n".encode() + metadata

        ids = {"repository": 1, "run": 2, "artifact_name": "example"}
        result = verify_provider(payload, delivery, receipt("Fri, 04 Dec 2026 10:01:00 GMT"), **ids)
        self.assertEqual(result["packet_sha256"], sha256(payload).hexdigest())
        with self.assertRaisesRegex(ValueError, "precede"):
            verify_provider(payload, delivery, receipt("Sat, 05 Dec 2026 11:00:00 GMT"), **ids)
        with self.assertRaisesRegex(ValueError, "digest"):
            verify_provider(payload, delivery + b"z", receipt("Fri, 04 Dec 2026 10:01:00 GMT"), **ids)
