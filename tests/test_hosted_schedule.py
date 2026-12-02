from datetime import datetime, timezone
import unittest

from ops.hosted_schedule import monthly_budget, trial_slots


class HostedScheduleTests(unittest.TestCase):
    def test_gw15_slots_never_extend_the_existing_guard(self):
        deadline = datetime(2026, 12, 12, 13, 30, tzinfo=timezone.utc)
        result = list(trial_slots(deadline, 6))
        self.assertEqual([(slot.hour, slot.minute) for slot in result], [(n, 47) for n in range(7, 13)])
        self.assertEqual(monthly_budget(30, [result, result], 8),
                         {"job_starts": 44, "assumed_minutes": 88})
