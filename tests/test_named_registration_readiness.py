from unittest import TestCase

from research.tools.named_registration_readiness import classify


class NamedRegistrationReadinessTests(TestCase):
    def test_only_explicit_unused_named_substitutes_supply_negative_labels(self):
        roster = {"players": [{"id": str(i), "position": role}
                              for i, role in enumerate(("Defender", "Substitute", "Defender", "Substitute"), 1)]}
        labels = {(8, 1): {"minutes": 90, "starts": 1}, (8, 2): {"minutes": 0, "starts": 0},
                  (8, 3): {"minutes": 0, "starts": 0}, (8, 9): {"minutes": 0, "starts": 0}}
        result = classify(roster, 8, {str(i): i for i in range(1, 10)}, labels)
        self.assertEqual(result, {"explicit_positive_minutes": 1, "explicit_named_unused": 1,
                                  "ambiguous_zero_minutes": 1, "unbound_or_missing_outcome": 1})
