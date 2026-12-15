from datetime import datetime, timedelta, timezone
import unittest

from research.tools.commentary_exposure import predict, replay, side_samples


class CommentaryExposureTests(unittest.TestCase):
    def sample_side(self):
        roster = [{"id": str(p), "position": "Midfielder"} for p in range(1, 12)]
        roster.extend({"id": str(p), "position": "Substitute", "subPosition": "Forward"} for p in (12, 13))
        lineup = {"formation": {"lineup": [list(range(1, 12))]}, "players": roster}
        substitutions = [{"playerOnId": 12, "playerOffId": 11}]
        labels = {(101, p): (90 if p < 11 else 45, int(p <= 11)) for p in range(1, 13)}
        codes = {str(p): p for p in range(1, 14)}
        totals = {"attempts_reconciled": True, "on_target_reconciled": True,
                  "official_team_statistics": {"attempts": 2, "on_target": 1}}
        shots = {"11": {"attempts": 2, "on_target": 1}}
        return lineup, substitutions, shots, codes, labels, totals

    def test_zero_shots_require_a_verified_positive_appearance(self):
        lineup, substitutions, shots, codes, labels, totals = self.sample_side()
        result, problem = side_samples(101, lineup, substitutions, shots, codes, labels, totals)
        self.assertIsNone(problem)
        self.assertEqual(len(result), 12)
        self.assertEqual(sum(row["attempts"] == 0 for row in result), 11)
        self.assertNotIn(13, {row["player"] for row in result})
        labels.pop((101, 12))
        self.assertEqual(side_samples(101, lineup, substitutions, shots, codes, labels, totals),
                         ([], "incomplete_player_minutes"))

    def test_unseen_shooter_and_mismatched_denominator_reject_entire_side(self):
        lineup, substitutions, shots, codes, labels, totals = self.sample_side()
        shots["13"] = {"attempts": 1, "on_target": 1}
        self.assertEqual(side_samples(101, lineup, substitutions, shots, codes, labels, totals),
                         ([], "attempt_without_exposure"))
        totals["attempts_reconciled"] = False
        self.assertEqual(side_samples(101, lineup, substitutions, shots, codes, labels, totals),
                         ([], "team_totals_disagree"))

    def test_roles_and_rate_inputs_remain_prior_only(self):
        moment = datetime(2026, 12, 5, tzinfo=timezone.utc)
        def row(player, week, role, attempts):
            return dict(player=player, role=role, week=week, fixture=week, minutes=45,
                        attempts=attempts, on_target=0, kickoff=moment + timedelta(days=week),
                        available_at=moment + timedelta(days=8))
        prior = [row(1, 1, "Defender", 0), row(2, 1, "Defender", 2)]
        target = row(1, 2, "Forward", 1)
        role, rates = predict(prior, 1, "attempts")
        self.assertEqual(role, "Defender")
        self.assertEqual(rates["individual"], 0)
        deadline = {2: moment + timedelta(days=2)}
        observed = replay(prior + [target], deadline, strict=False)
        self.assertIn("attempts/Defender", observed["pooled"])
        self.assertNotIn("attempts/Forward", observed["pooled"])
        self.assertEqual(replay(prior + [target], deadline, strict=True)["pooled"], {})

    def test_outgoing_player_must_have_been_active(self):
        lineup, substitutions, shots, codes, labels, totals = self.sample_side()
        substitutions[0]["playerOffId"] = 13
        self.assertEqual(side_samples(101, lineup, substitutions, shots, codes, labels, totals),
                         ([], "invalid_lineup_substitutions"))

    def test_prior_minutes_sensitivity_does_not_read_target_minutes(self):
        kickoff = datetime(2026, 12, 1, tzinfo=timezone.utc)
        prior = [dict(player=p, role="Forward", week=1, fixture=1, minutes=45,
                      attempts=1, on_target=0, kickoff=kickoff, available_at=kickoff) for p in (1, 2)]
        target = prior[0] | {"week": 2, "fixture": 2, "kickoff": kickoff + timedelta(days=5)}
        deadline = {2: kickoff + timedelta(days=4)}
        estimate = replay(prior + [target], deadline, strict=False, prior_minutes=True)
        changed_minutes = replay(prior + [target | {"minutes": 90}], deadline, strict=False, prior_minutes=True)
        self.assertEqual(estimate, changed_minutes)

    def test_event_disagreement_retains_both_directions_and_missing_side(self):
        from research.tools.commentary_exposure import event_gap

        result = event_gap({"shots": 12, "shots_on_target": 2},
                           {"attempts": 10, "on_target": 3}, admitted=False)
        self.assertEqual(result["attempts_fewer_descriptions"], 2)
        self.assertEqual(result["on_target_extra_descriptions"], 1)
        self.assertEqual(result["attempts_excluded_from_exposure"], 12)
        missing = event_gap({"shots": 11}, None, admitted=False)
        self.assertEqual(missing["attempts_without_commentary_side"], 11)
        self.assertEqual(missing["on_target_unknown_official_sides"], 1)

    def test_extended_round_uses_original_late_check_receipt(self):
        from research.tools.commentary_exposure import official_events

        self.assertNotIn(7, official_events())
        payload, available, _ = official_events((7,))[7]
        self.assertTrue(payload)
        self.assertEqual(available, datetime(2026, 12, 8, 5, 2, 2, 644909, tzinfo=timezone.utc))

    def test_extended_event_group_binds_all_five_distinct_rounds(self):
        from hashlib import sha256
        from research.tools.commentary_exposure import official_events

        events = official_events(range(3, 8))
        self.assertEqual(len({sha256(events[week][0]).hexdigest() for week in range(3, 8)}), 5)
        self.assertTrue(all(events[week][1].date().isoformat() == "2026-12-08" for week in range(3, 8)))
