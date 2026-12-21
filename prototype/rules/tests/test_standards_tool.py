import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import standards_tool as st

REGISTER, DOCS = st.load()


@unittest.skipUnless(DOCS, "source PDFs or pdftotext not available")
class StandardsRulesTest(unittest.TestCase):
    def problems(self, change):
        register = copy.deepcopy(REGISTER)
        change(register)
        return " ".join(st.errors(register, DOCS))

    def test_register_is_clean_and_rendered(self):
        self.assertEqual(st.errors(REGISTER, DOCS), [])
        self.assertEqual(st.RENDERED.read_text(encoding="utf-8"), st.render(REGISTER))

    def test_altered_quote_is_caught(self):
        def change(r):
            r["rules"][0]["quote"] = r["rules"][0]["quote"].replace("must", "may")
        self.assertIn("STD-01: quote is not in STD-001 section 4", self.problems(change))

    def test_real_quote_cited_in_the_wrong_section_is_caught(self):
        def change(r):
            r["rules"][0]["where"] = {"doc": "STD-001", "section": 5}
        self.assertIn("quote is not in STD-001 section 5", self.problems(change))

    def test_pieces_must_come_in_order(self):
        self.assertTrue(st.quote_in("a ... c", "a b c"))
        self.assertFalse(st.quote_in("c ... a", "a b c"))

    def test_unknown_section_is_caught(self):
        def change(r):
            r["rules"][0]["where"] = {"doc": "STD-001", "section": 99}
        self.assertIn("STD-001 has no section 99", self.problems(change))

    def test_dropped_section_is_reported(self):
        def change(r):
            r["rules"] = [x for x in r["rules"] if x["where"]["section"] != 7
                          or x["where"]["doc"] != "STD-001"]
        self.assertIn("STD-001 7", self.problems(change))

    def test_automatic_rule_without_a_fail_case_is_caught(self):
        def change(r):
            del r["rules"][0]["fail"]
        self.assertIn("STD-01: needs a pass and a fail case", self.problems(change))

    def test_duplicate_id_is_caught(self):
        def change(r):
            r["rules"][1]["id"] = r["rules"][0]["id"]
        self.assertIn("STD-01: ID used twice", self.problems(change))


if __name__ == "__main__":
    unittest.main()
