import copy
import os
import subprocess
import sys
import unittest
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import build_ontology as bo


class OntologyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = bo.load_inputs()
        cls.files, cls.results = bo.outputs(cls.data)

    def test_inputs_have_no_broken_references(self):
        self.assertEqual(bo.input_errors(self.data), [])

    def test_broken_reference_is_reported(self):
        data = copy.deepcopy(self.data)
        data["concepts"]["concepts"][0]["term"] = "nobody"
        self.assertIn("nobody", " ".join(bo.input_errors(data)))

    def test_broken_rule_is_reported(self):
        data = copy.deepcopy(self.data)
        data["concepts"]["rules"][0]["kind"] = "sometimes"
        self.assertIn("sometimes", " ".join(bo.input_errors(data)))

    def test_turtle_files_parse(self):
        for name, content in self.files.items():
            if name.endswith(".ttl"):
                self.assertGreater(len(Graph().parse(data=content, format="turtle")), 0)

    def test_generated_files_are_current(self):
        for name, content in self.files.items():
            self.assertEqual((bo.OUT / name).read_text(encoding="utf-8"), content, name)

    def test_output_is_the_same_in_another_process(self):
        for seed in ("1", "2"):
            result = subprocess.run(
                [sys.executable, str(HERE / "build_ontology.py"), "--check"],
                env=dict(os.environ, PYTHONHASHSEED=seed),
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unclassified_copy_of_tax_id_is_found(self):
        copies = {row[0]: row[2] for row in self.results["unclassified_copies"]}
        self.assertEqual(copies["source_client.tax_id"], "CONFIDENTIAL-COMM")
        published = {t["name"] for t in self.data["contract"]["schema"]}
        self.assertFalse({f.split(".")[0] for f in copies} & published)

    def test_which_holdings_count(self):
        counts = {row[0]: row[1] for row in self.results["exposure"]}
        self.assertEqual(counts, {
            "Commercial loan": "yes", "Personal loan": "yes",
            "Deposit account": "no", "Trade or guarantee": "undecided",
        })

    def test_impact_of_exposure(self):
        impact = {tuple(row) for row in self.results["impact"]}
        for expected in (
            ("Field", "client_360.exposure_total"),
            ("Quality rule", "CUS-REC-01"),
            ("Term waiting on the same question", "Utilized Credit Balance"),
            ("Field of a waiting term", "holding.outstanding_balance"),
            ("Field of a counted holding (to check)",
             "client_360.personal_exposure_total"),
            ("Concept", "Trade or guarantee"),
        ):
            self.assertIn(expected, impact)
        self.assertNotIn(("Concept", "Exposure"), impact)

    def test_path_from_personal_loan_to_company(self):
        self.assertEqual(
            [row[:3] for row in self.results["person"]],
            [["Personal loan", "borrowed by", "Person"],
             ["Person", "linked to", "Commercial client"]])
        self.assertIsNotNone(self.results["person"][1][3])


if __name__ == "__main__":
    unittest.main()
