import unittest

from algoagent_toolkit import BM25Index, Document, Rule, fuse_rankings, pack_context, route


class ToolkitTests(unittest.TestCase):
    def test_lexical_retrieval_and_stable_ties(self):
        index = BM25Index([
            Document("b", "Refunds café"), Document("a", "Refunds café"),
            Document("c", "Track shipment"), Document("d", ""),
        ])
        self.assertEqual([hit.document.id for hit in index.search("CAFE\u0301")], ["a", "b"])
        self.assertEqual(index.search("missing"), [])
        self.assertEqual(index.search("refunds", limit=0), [])
        self.assertEqual(BM25Index([]).search("refunds"), [])

    def test_retrieval_rejects_duplicate_document_ids(self):
        with self.assertRaises(ValueError):
            BM25Index([Document("a", "one"), Document("a", "two")])

    def test_rank_fusion_deduplicates_before_scoring(self):
        self.assertEqual(fuse_rankings([["a", "a", "b"], ["b", "c"]]), ["b", "a", "c"])
        self.assertEqual(fuse_rankings([]), [])

    def test_context_fits_budget_and_maps_sources(self):
        packed = pack_context([
            Document("oversized", "x" * 100), Document("a", "first"),
            Document("copy", " first "), Document("a", "changed"), Document("b", "second"),
        ], max_chars=35)
        self.assertEqual(packed.source_ids, ("a", "b"))
        self.assertEqual(packed.text, "[Source 1]\nfirst\n\n[Source 2]\nsecond")
        self.assertEqual(pack_context([Document("a", "x")], max_chars=0).text, "")

    def test_router_uses_first_match_then_explicit_fallback(self):
        rules = [Rule("review", lambda fields: fields.get("approval") is True),
                 Rule("lookup", lambda fields: fields.get("event") == "refund")]
        self.assertEqual(route({"approval": True, "event": "refund"}, rules), "review")
        self.assertEqual(route({"event": "refund"}, rules), "lookup")
        self.assertEqual(route({}, rules, default="triage"), "triage")
        self.assertIsNone(route({}, rules))
