import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import changes  # noqa: E402

STANDARDS = {"rules": [
    {"id": "STD-01", "where": {"doc": "STD-001", "section": 3}},
    {"id": "SOP-02", "where": {"doc": "SOP-002", "section": 2},
     "also": {"doc": "STD-001", "section": 3}}]}
BCBS = {"rules": [{"id": "B239-01", "where": {"paragraph": 45}, "also": {"footnote": 7}}]}
CITED = changes.citations(STANDARDS, BCBS)
BASE = {"STD-001 section 3": "a", "SOP-002 section 2": "b", "BCBS239 paragraph 45": "c",
        "BCBS239 footnote 7": "d", "BCBS239 paragraph 60": "e"}


class ChangesTest(unittest.TestCase):
    def test_citations_cover_where_and_also_in_both_registers(self):
        self.assertEqual(CITED["STD-001 section 3"], ["SOP-02", "STD-01"])
        self.assertEqual(CITED["BCBS239 footnote 7"], ["B239-01"])

    def test_same_text_is_no_change(self):
        found = changes.compare(BASE, dict(BASE), CITED)
        self.assertEqual(changes.report(found), [])

    def test_a_changed_section_names_every_rule_that_cites_it(self):
        now = dict(BASE, **{"STD-001 section 3": "z"})
        found = changes.compare(BASE, now, CITED)
        self.assertEqual(found["rules"], ["SOP-02", "STD-01"])
        self.assertIn("Changed: STD-001 section 3 (cited by SOP-02, STD-01)",
                      changes.report(found))

    def test_a_section_that_went_missing_counts_as_a_change(self):
        now = {k: v for k, v in BASE.items() if k != "BCBS239 paragraph 45"}
        found = changes.compare(BASE, now, CITED)
        self.assertEqual(found["removed"], ["BCBS239 paragraph 45"])
        self.assertEqual(found["rules"], ["B239-01"])

    def test_a_changed_section_no_rule_cites_is_listed_to_read(self):
        found = changes.compare(BASE, dict(BASE, **{"BCBS239 paragraph 60": "q"}), CITED)
        self.assertEqual(found["rules"], [])
        self.assertEqual(found["uncited"], ["BCBS239 paragraph 60"])
        self.assertTrue(any("may be in one" in l for l in changes.report(found)))

    def test_a_new_section_is_reported(self):
        found = changes.compare(BASE, dict(BASE, **{"STD-001 section 8": "n"}), CITED)
        self.assertEqual(found["added"], ["STD-001 section 8"])

    def test_spacing_and_page_breaks_do_not_change_the_hash(self):
        self.assertEqual(changes.digest("Each  bank\n must\fhold data"),
                         changes.digest("Each bank must hold data"))
        self.assertNotEqual(changes.digest("must hold data"), changes.digest("should hold data"))

    @unittest.skipUnless(shutil.which("pdftotext") and changes.BASELINE.exists(),
                         "needs pdftotext and a baseline")
    def test_the_documents_in_the_repository_match_their_baseline(self):
        now, _ = changes.current()
        self.assertEqual(changes.report(changes.compare(changes.load_baseline(), now, {})), [])


if __name__ == "__main__":
    unittest.main()
