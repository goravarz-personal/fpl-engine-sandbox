import unittest
from types import SimpleNamespace

from research.tools.registration_audit import classify


class RegistrationAuditTests(unittest.TestCase):
    def test_omission_and_explicit_unused_are_distinct(self):
        label = SimpleNamespace(player_id=42, fixture_id=17, minutes=0)
        self.assertEqual(classify(label, 2, {}), "no_admitted_match_sheet")
        self.assertEqual(classify(label, 2, {17: {}}), "omitted_or_unmapped")
        self.assertEqual(classify(label, 2, {17: {42: {2}}}), "named_unused")
        self.assertEqual(classify(label, 2, {17: {42: {2, 5}}}), "conflicting_club_identity")
