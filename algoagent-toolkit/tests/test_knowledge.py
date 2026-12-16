import unittest

from algoagent_toolkit import (
    BM25Index, Document, KnowledgeBase, chunk, evaluate_search, keywords, summarize,
)


class KnowledgeTests(unittest.TestCase):
    def test_offsets_and_coverage(self):
        doc = Document("a", "  Résumé 🧭 abc   longunbrokenword\n123. ")
        for size in range(1, 12):
            for overlap in range(size):
                pieces = chunk(doc, size=size, overlap=overlap)
                offsets = set()
                for piece in pieces:
                    self.assertEqual(doc.text[piece.start:piece.end], piece.text)
                    self.assertLessEqual(len(piece.text), size)
                    offsets.update(range(piece.start, piece.end))
                self.assertFalse(any(i not in offsets and not c.isspace() for i, c in enumerate(doc.text)))
        with self.assertRaises(ValueError):
            chunk(doc, size=4, overlap=4)

    def test_scoped_search_and_aliases(self):
        docs = [Document("public", "Unopened items qualify for returns."),
                Document("internal", "Refund amounts and returns history.")]
        kb = KnowledgeBase(docs, aliases={"refund": "returns"})
        self.assertEqual(kb.search("refund", source_ids=["public"])[0].source_id, "public")
        self.assertEqual(kb.search("returns", source_ids=[]), [])
        self.assertEqual(kb.search("items", min_matches=2), [])
        self.assertEqual(kb.search("unrelated"), [])
        self.assertEqual(BM25Index(docs).search("refund", allowed_ids=[]), [])
        with self.assertRaises(ValueError):
            KnowledgeBase(docs + docs)

    def test_diversity_and_deduplication(self):
        docs = [Document("a", "Coffee coffee coffee dark roast."),
                Document("b", "Coffee coffee dark roast."),
                Document("c", "Coffee prices rose."),
                Document("d", "Coffee prices rose.")]
        results = KnowledgeBase(docs).search("coffee", diversity=0.9)
        self.assertEqual([item.source_id for item in results], ["a", "c", "b"])

    def test_evidence_intersects_metadata_and_scope(self):
        docs = [Document("a", "Return policy A"), Document("b", "Return policy B")]
        kb = KnowledgeBase(docs, metadata={"a": {"region": "US"}, "b": {"region": "IN"}})
        self.assertFalse(kb.evidence("return", where={"region": "IN"}, source_ids=["a"]).sources)
        self.assertEqual(kb.evidence("return", max_chars=2).text, "")
        evidence = kb.evidence("return", where={"region": "IN"})
        self.assertEqual(evidence.sources[0].source_id, "b")
        self.assertEqual(evidence.text, "[Source 1]\nReturn policy B")

    def test_summary_preserves_source_and_order(self):
        source = Document("handbook", "Returns take 7 days. Shipping is free!\nReturns require receipts.")
        results = summarize(source, query="returns")
        self.assertEqual([p.text for p in results], ["Returns take 7 days.", "Returns require receipts."])
        self.assertEqual(summarize(source, query="xyz"), [])
        self.assertTrue(all(source.text[p.start:p.end] == p.text for p in summarize(source)))
        self.assertEqual(keywords("Rain. Sun rain and Sun.", ignore=["and"]), ["rain", "sun"])

    def test_retrieval_metrics(self):
        report = evaluate_search(lambda _: ["z", "z", "a", "b"], {"first": ["a", "b"], "second": ["x"]}, k=2)
        self.assertEqual(report.recall, 0.25)
        self.assertEqual(report.mean_reciprocal_rank, 0.25)
        self.assertEqual(report.missed_queries, ("second",))
