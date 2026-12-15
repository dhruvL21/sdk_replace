import unittest

from algoagent_toolkit import DecisionRule, Policy, ReplayCase, Step, match_records, plan, replay


class DecisionWorkflowTests(unittest.TestCase):
    def test_policy_priority_missing_input_and_replay(self):
        policy = Policy([
            DecisionRule("exception", "deny", lambda facts: facts["final_sale"], "policy/v1#exceptions", 10),
            DecisionRule("standard", "allow", lambda facts: facts["days"] <= 30, "policy/v1#returns"),
        ], required_fields=("days", "final_sale"))
        result = policy.evaluate({"days": 4, "final_sale": True})
        self.assertEqual((result.outcome, result.rule_ids, result.evidence),
                         ("deny", ("exception",), ("policy/v1#exceptions",)))
        self.assertEqual(policy.evaluate({"days": 0}).missing_fields, ("final_sale",))
        self.assertEqual(policy.evaluate({"days": 31, "final_sale": False}).reason, "no_matching_rule")
        report = replay([ReplayCase("missing", {"days": 0}, None),
                         ReplayCase("bad-label", {"days": 2, "final_sale": False}, "deny")], policy.evaluate)
        self.assertEqual((report.total, report.correct, report.abstained, report.mismatches),
                         (2, 1, 1, ("bad-label",)))

    def test_conflicting_policy_abstains(self):
        policy = Policy([
            DecisionRule("a", "allow", lambda _: True, "policy#a"),
            DecisionRule("b", "deny", lambda _: True, "policy#b"),
        ])
        result = policy.evaluate({})
        self.assertIsNone(result.outcome)
        self.assertEqual(result.reason, "conflicting_rules")
        self.assertEqual(result.rule_ids, ("a", "b"))

    def test_record_matching_preserves_ambiguity(self):
        matches = match_records({"one": "acme", "two": "Beta Suplies", "three": ""},
                                {"a": "ACME", "b": " acme ", "c": "Beta Supplies"}, review_threshold=0.8)
        self.assertEqual([(m.method, m.candidate_ids) for m in matches],
                         [("ambiguous", ("a", "b")), ("review", ("c",)), ("missing", ())])

    def test_plan_previews_dependencies_and_rejects_invalid_graph(self):
        steps = plan([Step("publish", ("review",), True), Step("review"), Step("other")], goals=["publish"])
        self.assertEqual([step.id for step in steps], ["review", "publish"])
        self.assertTrue(steps[-1].requires_approval)
        with self.assertRaisesRegex(ValueError, "cycle"):
            plan([Step("a", ("b",)), Step("b", ("a",))], goals=["a"])
        with self.assertRaisesRegex(ValueError, "Unknown step"):
            plan([Step("a", ("b",))], goals=["a"])
