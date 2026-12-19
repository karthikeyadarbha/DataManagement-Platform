"""The model's answers become drafts, and nothing outside the register does."""

import sys
import unittest
from pathlib import Path

ASSESSMENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ASSESSMENT))

import draft_mappings as mapper

ELEMENTS = {"CDE-004": {"cde": "CDE-004", "name": "Tax Identification Number",
                        "definition": "Government-issued tax ID.",
                        "owner": "Head of Client Operations"}}
SOURCE = {"source_id": "a", "name": "System A", "owner": "Head of deposits",
          "row_count": 3, "columns": [
              {"name": n, "type": "text", "blank": 0, "distinct": 3, "repeated": 0}
              for n in ("tax_id", "note")]}


def drafted(*answers):
    replies = iter(answers)

    def answer(model, instructions, prompt, field, choices):
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return mapper.draft([SOURCE], ELEMENTS, "test-model", answer)


class DraftTest(unittest.TestCase):
    def test_drafts_carry_element_and_owner(self):
        (tax, note), failed = drafted({"element": "CDE-004", "reason": "r"},
                                      {"answer": "yes", "reason": "r"},
                                      {"element": "none", "reason": "r"})
        self.assertEqual(failed, [])
        self.assertEqual((tax["id"], tax["element"], tax["owner"]),
                         ("mapping:a.tax_id", "CDE-004", "Head of Client Operations"))
        self.assertIn("holds CDE-004 Tax Identification Number", tax["statement"])
        self.assertEqual((note["element"], note["owner"]), ("none", "Head of deposits"))
        self.assertIn("no critical data element", note["statement"])

    def test_a_suggestion_the_second_check_refuses_is_still_shown(self):
        (tax, _), failed = drafted({"element": "CDE-004", "reason": "r"},
                                   {"answer": "no", "reason": "r"},
                                   {"element": "none", "reason": "r"})
        self.assertEqual((failed, tax["element"], tax["owner"]),
                         ([], "none", "Head of deposits"))
        evidence = dict(tax["evidence"])
        self.assertIn("CDE-004", evidence["First suggestion"])
        self.assertIn("did not agree", evidence["Second check"])

    def test_an_answer_outside_the_register_is_dropped(self):
        drafts, failed = drafted({"element": "CDE-999", "reason": "r"}, OSError())
        self.assertEqual((drafts, failed), ([], ["a.tax_id", "a.note"]))

    def test_the_model_is_told_names_and_counts(self):
        prompt = mapper.question(SOURCE, SOURCE["columns"][0], ELEMENTS)
        for text in ("System A", "tax_id", "Rows: 3", "CDE-004"):
            self.assertIn(text, prompt)

    def test_only_a_model_on_this_machine_is_called(self):
        self.assertTrue(mapper.OLLAMA.startswith("http://127.0.0.1:"))


if __name__ == "__main__":
    unittest.main()
