import unittest

from algoagent_toolkit import Agent, Document, Field, IntentClassifier, QuestionAnswerer, Tool


class QuestionAnswererTests(unittest.TestCase):
    def setUp(self):
        self.shipping = Document("shipping", "Order tracking is free.\n  Standard delivery takes five days.")
        self.returns = Document("returns", "Returns are accepted within 30 days.")
        self.qa = QuestionAnswerer([self.shipping, self.returns], aliases={"shipping": "delivery"})

    def test_original_sentence_and_offsets(self):
        answer = self.qa.answer("What is standard shipping?")
        self.assertEqual(answer.status, "answered")
        self.assertEqual(answer.text, "[Source 1]\nStandard delivery takes five days.")
        (source,) = answer.sources
        self.assertEqual(source.source_id, self.shipping.id)
        self.assertEqual(self.shipping.text[source.start:source.end], source.text)

    def test_abstention_and_source_scope(self):
        self.assertEqual(self.qa.answer("What is it?").status, "empty_query")
        self.assertEqual(self.qa.answer("What is expedited delivery?").status, "no_match")
        self.assertEqual(self.qa.answer("delivery", source_ids=["returns"]).status, "no_match")
        self.assertEqual(self.qa.answer("delivery", source_ids=[]).status, "no_match")
        self.assertEqual(self.qa.answer("delivery", max_chars=4).status, "budget_exceeded")
        self.assertEqual(self.qa.answer("expedited delivery", min_coverage=0.5).status, "answered")

    def test_budget_and_source_limit(self):
        qa = QuestionAnswerer([
            Document("long", "Shipping shipping includes tracking for every shipment."),
            Document("short", "Shipping is free."),
            Document("other", "Shipping is daily."),
        ])
        answer = qa.answer("shipping", max_chars=30, limit=1)
        self.assertEqual(len(answer.sources), 1)
        self.assertLessEqual(len(answer.text), 30)
        self.assertNotEqual(answer.sources[0].source_id, "long")


class IntentClassifierTests(unittest.TestCase):
    def test_novel_wording_dispatches_to_registered_tool(self):
        classifier = IntentClassifier({
            "shipping": ["standard delivery time", "delivery shipping estimate"],
            "returns": ["return item refund", "return refund deadline"],
        })
        qa = QuestionAnswerer([Document("shipping-policy", "Standard delivery takes five days.")])
        agent = Agent([Tool("shipping", qa.answer, {"question": Field(max_length=300)})])
        question = "What is standard delivery?"
        prediction = classifier.predict(question)
        self.assertEqual(prediction.label, "shipping")
        self.assertAlmostEqual(sum(score for _, score in prediction.scores), 1.0)
        result = agent.call(prediction.label, {"question": question})
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.output.sources[0].source_id, "shipping-policy")

    def test_unknown_terms_ties_and_score_threshold(self):
        classifier = IntentClassifier({"billing": ["common invoice"], "support": ["common login"]})
        self.assertEqual(classifier.predict("weather").reason, "no_known_terms")
        self.assertEqual(classifier.predict("common", min_margin=0).reason, "ambiguous")
        self.assertEqual(classifier.predict("invoice", min_score=0.99).reason, "low_score")

    def test_training_validation(self):
        with self.assertRaises(ValueError):
            IntentClassifier({"billing": ["invoice"], "support": []})
