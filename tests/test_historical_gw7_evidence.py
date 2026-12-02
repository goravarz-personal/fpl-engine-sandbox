import base64
import gzip
from hashlib import sha1, sha256
import json
from pathlib import Path
import unittest

from fpl_engine.archived_bootstrap import archived_prices


class HistoricalGameweekSevenTests(unittest.TestCase):
    def test_wayback_bytes_match_cdx_and_both_api_events_agree(self):
        source = (Path(__file__).resolve().parents[1]
                  / "research/sources/official/2022-23-gw7")
        cdx = json.loads((source / "bootstrap-cdx.json").read_bytes())
        receipts = json.loads((source / "receipts.json").read_bytes())
        self.assertEqual(len(receipts), 2)
        for receipt in receipts:
            with self.subTest(origin=receipt["memento"]):
                ts = receipt["source_url"].split("/")[4].removesuffix("id_")
                raw = (source / f"bootstrap-{ts}.json.gz").read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), receipt["sha256"])
                expected = next(row[5] for row in cdx[1:] if row[1] == ts)
                self.assertEqual(base64.b32encode(sha1(raw).digest()).decode(), expected)
                events = {row["id"]: row for row in json.loads(gzip.decompress(raw))["events"]}
                self.assertEqual(events[7]["deadline_time"], "2022-09-10T10:00:00Z")
                self.assertTrue(events[7]["finished"] and events[7]["data_checked"])
                self.assertEqual(events[8]["deadline_time"], "2022-09-16T17:30:00Z")
                captured, deadline, prices = archived_prices(raw, receipt, cdx, 8)
                self.assertLess(captured, deadline)
                self.assertEqual(len(prices), receipt["players"])
                with self.assertRaisesRegex(ValueError, "next event"):
                    archived_prices(raw, receipt, cdx, 7)
                with self.assertRaisesRegex(ValueError, "differs"):
                    archived_prices(raw + b"changed", receipt, cdx, 8)
