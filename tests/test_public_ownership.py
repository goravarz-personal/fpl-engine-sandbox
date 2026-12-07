import unittest

from fpl_engine.public_ownership import reconstruct_purchase_bases


class PublicOwnershipTests(unittest.TestCase):
    def test_published_purchase_bases_exclude_later_and_temporary_transactions(self):
        picks = [{"element": i} for i in range(1, 16)]

        def move(event, day, out, incoming, cost):
            return {"event": event, "time": f"2026-12-{day:02}T12:00:00Z",
                    "element_out": out, "element_in": incoming, "element_in_cost": cost}

        transfers = [
            move(10, 1, 30, 1, 60),
            move(11, 2, 31, 1, 67),  # Temporary acquisition.
            move(12, 3, 32, 2, 45),
            move(12, 3, 33, 4, 50),
            move(12, 3, 4, 34, 52),  # Ambiguous ordering.
            move(12, 5, 2, 35, 44),  # After the bound deadline.
            move(13, 3, 1, 36, 57),  # Subsequent scoring event.
        ]
        chips = [{"event": 11, "name": "freehit"}]
        bases = reconstruct_purchase_bases(
            picks, transfers, chips, event=12, deadline="2026-12-04T18:00:00Z"
        )
        self.assertEqual(bases, {i: {1: 60, 2: 45}.get(i) for i in range(1, 16)})
        with self.assertRaisesRegex(ValueError, "temporary"):
            reconstruct_purchase_bases(
                picks, transfers, chips, event=11, deadline="2026-12-03T18:00:00Z"
            )
