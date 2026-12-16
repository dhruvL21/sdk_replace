import json
import unittest
from unittest.mock import Mock

from algoagent_toolkit import (
    Agent, Field, SessionMemory, Tool, classify, extract, extract_fields,
    parse_date, redact, render, validate,
)
from algoagent_toolkit.__main__ import support_agent


class AgentTests(unittest.TestCase):
    def test_support_agent_evidence_and_policy(self):
        agent = support_agent()
        shipping = agent.run("find shipping").output
        self.assertIn("three to five", shipping)
        self.assertNotIn("returns", shipping)
        self.assertIn("eligible (within_window", agent.run("return 30 days opened=false").output)
        self.assertIn("ineligible (opened", agent.run("return 4 days opened=true").output)
        self.assertIn("ineligible (late", agent.run("return 31 days opened=false").output)

    def setUp(self):
        self.handler = Mock(return_value="done")
        self.agent = Agent([
            Tool("lookup", self.handler, {"item": Field(max_length=5)}, (r"find (?P<item>\w+)",)),
            Tool("reserve", self.handler, {"n": Field(int, minimum=1, maximum=5)},
                 (r"reserve (?P<n>\S+)",), requires_approval=True),
        ])

    def test_tool_call_and_schema(self):
        result = self.agent.run("FIND ABC")
        self.assertEqual((result.status, result.output), ("ok", "done"))
        self.handler.assert_called_once_with(item="ABC")
        schema = json.loads(json.dumps(self.agent.schemas()))[1]["inputSchema"]
        self.assertEqual(schema["required"], ["n"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"]["n"], {"type": "integer", "minimum": 1, "maximum": 5})

    def test_previews_and_approval(self):
        self.assertEqual(self.agent.run("find ABC", preview=True).status, "preview")
        request = self.agent.run("reserve 3")
        self.assertEqual(request.status, "approval_required")
        self.assertEqual(self.agent.call("reserve", {"n": 3, "approved": True}).status, "invalid")
        self.assertEqual(self.agent.call("reserve", {"n": 3}, approved="yes").status, "approval_required")
        self.handler.assert_not_called()
        self.agent.call(request.tool, request.arguments, approved=True)
        self.handler.assert_called_once_with(n=3)

    def test_bad_inputs_never_dispatch(self):
        for text in ("reserve -1", "reserve 6", "reserve 1.5", "find abcdef", "a" * 5000):
            self.assertEqual(self.agent.run(text).status, "invalid")
        for text in ("do not reserve 4", "reserve 1 then reserve 2", "confirm"):
            self.assertEqual(self.agent.run(text).status, "unknown")
        self.assertEqual(self.agent.call("reserve", {}, approved=True).errors, {"n": "missing"})
        self.assertEqual(self.agent.call("reserve", {"n": True}).errors, {"n": "wrong_type"})
        self.handler.assert_not_called()

    def test_form_isolated_validated_and_preview_only(self):
        agent = Agent([Tool("send", self.handler, {"name": Field(), "amount": Field(int, minimum=1)})])
        form = agent.form("send")
        self.assertEqual(form.update({"name": "A"}).errors, {"amount": "missing"})
        self.assertEqual(form.update({"amount": -2, "name": "B"}).status, "invalid")
        ready = form.update({"amount": 5})
        self.assertEqual(ready.status, "preview")
        self.assertEqual(ready.arguments, {"name": "A", "amount": 5})
        self.assertEqual(agent.form("send").update({}).status, "incomplete")
        form.clear()
        self.assertEqual(form.update({"amount": 1}).errors, {"name": "missing"})
        self.handler.assert_not_called()

    def test_invalid_or_ambiguous_registration(self):
        with self.assertRaises(ValueError):
            Agent([Tool("check", self.handler, {}, (r"(?P<missing>.*)",))])
        agent = Agent([Tool(name, self.handler, {}, ("help",)) for name in ("one", "two")])
        self.assertEqual(agent.run("help").status, "ambiguous")
        self.handler.assert_not_called()

    def test_extract_validate_and_abstain(self):
        fields = {"days": Field(int, minimum=0), "opened": Field(bool)}
        patterns = {"days": r"days=(?P<value>\S+)", "opened": r"opened=(?P<value>\S+)"}
        self.assertEqual(extract_fields("days=8 opened=false", fields, patterns).output,
                         {"days": 8, "opened": False})
        bad = extract_fields("days=8 days=9 opened=maybe", fields, patterns)
        self.assertEqual(bad.errors, {"days": "conflicting_values", "opened": "wrong_type"})
        self.assertIsNone(bad.output)
        self.assertEqual(validate({"x": Field(float)}, {"x": float("nan")}), {"x": "non_finite"})
        self.assertEqual(validate({"x": Field(choices=("a",))}, {"x": "b"}), {"x": "invalid_choice"})
        self.assertEqual(validate({"x": Field(required=False)}, {}), {})

    def test_patterns_and_redaction(self):
        text = "Use name+work@example.org or +1 345 678 9012 and ID=REF-123"
        fields = extract(text)
        self.assertEqual([field.label for field in fields], ["email", "phone"])
        self.assertTrue(all(text[item.start:item.end] == item.value for item in fields))
        masked = redact(text, patterns={"id": r"ID=(?P<value>REF-\d+)"})
        self.assertEqual(masked, "Use [REDACTED] or [REDACTED] and ID=[REDACTED]")
        self.assertEqual(redact("ABABA", literals=["aba"]), "[REDACTED]")
        self.assertEqual(redact("abcdefgh", literals=["abc", "bcdef", "efgh"]), "[REDACTED]")

    def test_classify_and_render(self):
        labels = {"billing": ["invoice", "INVOICE", "bill"], "help": ["sign in"]}
        self.assertEqual(classify("billing", labels).reason, "insufficient_matches")
        self.assertEqual(classify("Invoice and sign-in", labels).reason, "ambiguous")
        self.assertEqual(classify("please sign in", labels).label, "help")
        self.assertEqual(render("Queue {name} {name.upper}", {"name": "A"}), "Queue A {name.upper}")
        self.assertEqual(parse_date("2024-02-29").day, 29)
        with self.assertRaises(ValueError):
            parse_date("2025-02-29")

    def test_isolated_expiring_memory(self):
        now = [0]
        memory = SessionMemory(clock=lambda: now[0], ttl=10, capacity=2)
        fields = {"n": [1]}
        memory.put("first", fields)
        fields["n"].append(2)
        memory.get("first")["n"].append(3)
        self.assertEqual(memory.get("first"), {"n": [1]})
        memory.put("second", 2)
        memory.put("third", 3)
        self.assertIsNone(memory.get("first"))
        memory.forget("second")
        self.assertIsNone(memory.get("second"))
        now[0] = 10
        self.assertIsNone(memory.get("third"))
        memory.put("new", 1)
        memory.clear()
        self.assertIsNone(memory.get("new"))
