import copy
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rules_tool as rt

REGISTER = yaml.safe_load(rt.REGISTER.read_text(encoding="utf-8"))
CONTRACT = yaml.safe_load(rt.CONTRACT.read_text(encoding="utf-8"))
TEXT = rt.source_text(REGISTER)


@unittest.skipUnless(TEXT, "source PDF or pdftotext not available")
class RegisterTest(unittest.TestCase):
    text = TEXT

    def problems(self, change):
        register = copy.deepcopy(REGISTER)
        change(register)
        return " ".join(rt.errors(register, self.text, CONTRACT))

    def test_register_is_clean_and_rendered(self):
        self.assertEqual(rt.errors(REGISTER, self.text, CONTRACT), [])
        self.assertEqual(rt.RENDERED.read_text(encoding="utf-8"), rt.render(REGISTER))

    def test_altered_quote_is_caught(self):
        def change(r):
            r["rules"][0]["quote"] = r["rules"][0]["quote"].replace("should", "must")
        self.assertIn("B239-01: quote is not in paragraph 34", self.problems(change))

    def test_real_quote_cited_in_the_wrong_place_is_caught(self):
        def change(r):
            r["rules"][0]["where"] = {"paragraph": 33}
        self.assertIn("quote is not in paragraph 33", self.problems(change))

    def test_dropped_paragraph_is_reported(self):
        self.assertIn("[22, 23, 24]",
                      self.problems(lambda r: r["not_drafted"].pop(0)))


if __name__ == "__main__":
    unittest.main()
