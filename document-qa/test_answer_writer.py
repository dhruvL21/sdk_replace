import unittest

from algoagent_toolkit import Document
from answer_writer import AnswerWriter


class StructuredAnswerTests(unittest.TestCase):
    def test_overview_without_intro_uses_topics_and_preserves_evidence(self):
        text = ("# Operations guide\n\n**Module users:** Manager,\nViewer.\n\n"
                "## Order tracking\n\n| Gross Sales | Sales before discounts |\n\n"
                "## Delivery windows\n")
        writer = AnswerWriter([Document("guide.md", text)])
        overview, sources = writer.overview()
        self.assertEqual(overview, "Operations guide covers Order tracking, Delivery windows.")
        for source in sources:
            self.assertEqual(text[source.start:source.end], source.text)
        self.assertIn("Manager and Viewer", writer.specialized("Who's this for?")[0])
        self.assertEqual(writer.specialized("Define Gross Sales")[0],
                         "Gross Sales means sales before discounts.")

    def test_mention_does_not_establish_support(self):
        writer = AnswerWriter([Document("notes.txt", "The team reviewed the Compass website.")])
        self.assertIn("unclear", writer.feature_status("Does it support Compass?")[0])
