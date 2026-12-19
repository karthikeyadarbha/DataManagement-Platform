import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import model_tool as mt


class GlossaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = mt._load(mt.MODEL_PATH)
        cls.original = mt._load(mt.GLOSSARY_PATH)

    def setUp(self):
        self.glossary = copy.deepcopy(self.original)

    def term(self, term_id):
        return next(t for t in self.glossary["terms"] if t["id"] == term_id)

    def errors(self):
        return " | ".join(mt.glossary_errors(self.glossary, self.model))

    def test_glossary_file_is_sound(self):
        self.assertEqual(self.errors(), "")

    def test_generated_page_is_current(self):
        self.assertEqual(
            mt.GLOSSARY_OUTPUT_PATH.read_text(encoding="utf-8"),
            mt.render_glossary(self.glossary),
        )

    def test_element_without_a_term(self):
        del self.term("lei")["cde"]
        self.assertIn("CDE-002 has no term", self.errors())

    def test_link_to_missing_field(self):
        self.term("lei")["fields"] = ["golden_client.nothing"]
        self.assertIn("no model field golden_client.nothing", self.errors())

    def test_term_without_definition(self):
        self.term("lei")["definition"] = ""
        self.assertIn("lei: no definition", self.errors())

    def test_approval_needs_history(self):
        self.term("lei")["status"] = "approved"
        self.assertIn("no approval history", self.errors())
        self.term("lei")["history"] = [
            {"date": "2027-01-01", "by": "owner", "decision": "approved"}
        ]
        self.assertEqual(self.errors(), "")

    def test_relation_to_missing_term(self):
        self.term("lei")["related"] = [{"type": "attribute_of", "term": "nobody"}]
        self.assertIn("unknown term nobody", self.errors())

    def test_tag_without_matching_term_is_listed(self):
        self.term("lei")["fields"] = []
        self.assertIn(
            "golden_client.lei", " ".join(mt.tags_to_settle(self.glossary, self.model))
        )


if __name__ == "__main__":
    unittest.main()
