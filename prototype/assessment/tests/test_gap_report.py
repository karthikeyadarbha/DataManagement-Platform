"""The gap report counts approved mappings only, and never calls a gap too soon."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ASSESSMENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ASSESSMENT))
sys.path.insert(0, str(ASSESSMENT.parent / "model"))

import gap_report
import scan_sources as scanner

GENERATOR = ASSESSMENT.parent / "spike" / "generate_sources.py"
ELEMENTS = [{"id": i, "name": n, "owner": "An owner"} for i, n in (
    ("CDE-002", "LEI"), ("CDE-003", "Legal name"), ("CDE-004", "Tax ID"),
    ("CDE-008", "Industry"))]
# What a reviewer should approve for the four synthetic systems.
KEY = {("reference", "legal_name"): "CDE-003", ("reference", "lei"): "CDE-002",
       ("reference", "tax_id"): "CDE-004", ("lending", "borrower_name"): "CDE-003",
       ("lending", "tax_id"): "CDE-004", ("deposits", "account_name"): "CDE-003",
       ("deposits", "tax_id"): "CDE-004", ("trade", "counterparty_name"): "CDE-003"}


class GapReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, str(GENERATOR), "--out", folder],
                           check=True, capture_output=True)
            cls.scan = scanner.scan(scanner.read_register(), folder)

    def mappings(self, approved=True, only=None):
        rows = []
        for source in self.scan:
            for column in source["columns"]:
                element = KEY.get((source["source_id"], column["name"]), "none")
                done = approved and (only is None or column["name"] in only)
                rows.append({
                    "source_id": source["source_id"], "column": column["name"],
                    "element": element,
                    "approved_element": element if done else None,
                    "state": "approved" if done else "drafted"})
        return rows

    def report(self, mappings, scan=None):
        report = gap_report.build(ELEMENTS, mappings, scan or self.scan)
        return report, {e["id"]: e for e in report["elements"]}

    def test_the_trial_gives_the_answers_in_the_brief(self):
        report, found = self.report(self.mappings())
        self.assertEqual({k: v["systems"] for k, v in found.items()},
                         {"CDE-002": 1, "CDE-003": 4, "CDE-004": 3, "CDE-008": 0})
        self.assertEqual({h["column"] for h in found["CDE-003"]["approved"]},
                         {"legal_name", "borrower_name", "account_name",
                          "counterparty_name"})
        self.assertNotIn("Trade system",
                         [h["system"] for h in found["CDE-004"]["approved"]])
        self.assertTrue(found["CDE-008"]["finding"].startswith("no source:"))
        self.assertEqual((report["columns"], report["reviewed"]), (23, 23))

    def test_drafts_do_not_count(self):
        report, found = self.report(self.mappings(approved=False))
        self.assertEqual(report["reviewed"], 0)
        self.assertEqual(found["CDE-004"]["systems"], 0)
        self.assertEqual(len(found["CDE-004"]["waiting"]), 3)
        self.assertIn("may still be found", found["CDE-004"]["finding"])

    def test_no_gap_is_declared_while_anything_is_unreviewed(self):
        _, found = self.report(self.mappings(only={"tax_id"}))
        self.assertEqual(found["CDE-004"]["systems"], 3)
        self.assertIn("20 of 23 columns are not reviewed", found["CDE-004"]["finding"])
        self.assertIn("yet", found["CDE-008"]["finding"])

    def test_nor_while_a_system_is_not_scanned(self):
        scan = [dict(s) for s in self.scan]
        scan[3].update(columns=[], row_count=None, problem="The file was not found.")
        _, found = self.report(self.mappings(), scan)
        self.assertIn("not scanned: Trade system", found["CDE-008"]["finding"])
        self.assertNotIn("no source:", found["CDE-008"]["finding"])

    def test_a_change_waiting_does_not_move_the_approved_answer(self):
        mappings = self.mappings()
        row = next(m for m in mappings if m["column"] == "lei")
        row.update(element="CDE-008", state="drafted")
        _, found = self.report(mappings)
        self.assertEqual((found["CDE-002"]["systems"], found["CDE-008"]["systems"]), (1, 0))
        self.assertEqual([h["column"] for h in found["CDE-008"]["waiting"]], ["lei"])


if __name__ == "__main__":
    unittest.main()
